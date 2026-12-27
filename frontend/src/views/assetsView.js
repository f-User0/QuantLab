/**
 * View 1: 因子与方法 (Academic Publishing Reading Canvas + Quiet Batch Curation Mode)
 */

import {
  batchActionAssets,
  curatedFileUrl,
  exportAssetUrl,
  exportBatchAssets,
  fetchAssetDetail,
  fetchAssets,
  patchAsset,
  rawFileUrl,
} from '../api.js';
import { emitToHost } from '../embed.js';
import { renderAllMath } from '../math.js';
import {
  ASSET_CLASS_CN,
  ASSET_CLASS_ORDER,
  cnAsset,
  cnAssetClass,
  cnDirection,
  cnFreq,
  cnFreqBucket,
  cnQualityTier,
  cnStatus,
  cnSubtype,
  esc,
  FREQ_BUCKET_CN,
  FREQ_BUCKET_ORDER,
  looksLikeLatex,
  showToast,
  state,
} from '../state.js';

let callbacks = {
  onJumpToRaw: null,
  onOpenLightbox: null,
  onSyncHash: null,
};

export function initAssetsView(cbs = {}) {
  callbacks = { ...callbacks, ...cbs };

  // Category segmented switch
  document.querySelectorAll('#assetCatSeg .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      setAssetCategory(btn.dataset.category);
    });
  });

  // Filters: 资产范围 | 频率范围 | 状态
  document.getElementById('assetClassSelect')?.addEventListener('change', (e) => {
    state.assetClass = e.target.value;
    state.assetDomain = '';
    loadAssets(0);
  });
  document.getElementById('assetFreqSelect')?.addEventListener('change', (e) => {
    state.assetFreq = e.target.value;
    loadAssets(0);
  });
  document.getElementById('assetStatusFilter')?.addEventListener('change', (e) => {
    const v = e.target.value;
    if (v === 'tier_s_empirical') {
      state.assetStatusFilter = '';
      state.assetQualityTier = 'tier_s_empirical';
    } else {
      state.assetStatusFilter = v;
      state.assetQualityTier = '';
    }
    loadAssets(0);
  });

  // Pagination
  document.getElementById('assetPrevBtn')?.addEventListener('click', () => assetPage(-1));
  document.getElementById('assetNextBtn')?.addEventListener('click', () => assetPage(1));

  // Quiet batch mode controls
  document.getElementById('batchToggleBtn')?.addEventListener('click', () => toggleBatchMode());
  document.getElementById('batchExitBtn')?.addEventListener('click', () => toggleBatchMode(false));
  document.getElementById('batchSelectAll')?.addEventListener('change', (e) => {
    const checked = e.target.checked;
    state.assetItems.forEach((item) => {
      if (checked) state.batchSelectedIds.add(item.asset_id);
      else state.batchSelectedIds.delete(item.asset_id);
    });
    renderAssetList();
    syncBatchUi();
  });

  document.getElementById('batchStatusSelect')?.addEventListener('change', async (e) => {
    const val = e.target.value;
    if (!val) return;
    e.target.value = '';
    await runBatchAction({ action: 'set_status', status: val }, `已批量设为「${cnStatus(val)}」`);
  });

  document.getElementById('batchToFactorBtn')?.addEventListener('click', () => {
    runBatchAction({ action: 'reclassify', asset_category: 'factor' }, '已批量转为「具体因子」');
  });
  document.getElementById('batchToMethodBtn')?.addEventListener('click', () => {
    runBatchAction({ action: 'reclassify', asset_category: 'methodology' }, '已批量转为「方法论」');
  });
  document.getElementById('batchArchiveBtn')?.addEventListener('click', () => {
    runBatchAction({ action: 'archive' }, '已批量归档所选条目');
  });
  document.getElementById('batchExportBtn')?.addEventListener('click', () => {
    runBatchExport();
  });

  // Delegated click handler on asset list
  document.getElementById('assetList')?.addEventListener('click', (e) => {
    const checkbox = e.target.closest('.li-checkbox');
    const itemEl = e.target.closest('.list-item');
    if (!itemEl) return;
    const assetId = itemEl.dataset.id;
    if (!assetId) return;

    if (checkbox) {
      e.stopPropagation();
      toggleBatchSelection(assetId, checkbox.checked);
      return;
    }

    if (state.batchMode && (e.metaKey || e.ctrlKey || e.shiftKey)) {
      toggleBatchSelection(assetId);
      return;
    }

    selectAsset(assetId);
  });

  // Close export dropdown on outside click
  document.addEventListener('click', () => {
    const menu = document.getElementById('exportMenu');
    if (menu) menu.classList.add('hidden');
  });
}

export function setAssetCategory(cat, reload = true) {
  state.assetCategory = cat === 'methodology' ? 'methodology' : 'factor';
  document.querySelectorAll('#assetCatSeg .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.category === state.assetCategory);
  });
  if (reload) loadAssets(0);
}

export function applyExternalFilter(filter = {}) {
  if (filter.category === 'factor' || filter.category === 'methodology') {
    setAssetCategory(filter.category, false);
  }
  if (typeof filter.asset_class === 'string') {
    state.assetClass = filter.asset_class;
    const el = document.getElementById('assetClassSelect');
    if (el) el.value = filter.asset_class;
  }
  if (typeof filter.freq === 'string') {
    state.assetFreq = filter.freq;
    const el = document.getElementById('assetFreqSelect');
    if (el) el.value = filter.freq;
  }
  if (typeof filter.domain === 'string') {
    state.assetDomain = filter.domain;
  }
  if (typeof filter.verification_status === 'string') {
    state.assetStatusFilter = filter.verification_status;
    state.assetQualityTier = '';
    const el = document.getElementById('assetStatusFilter');
    if (el) el.value = filter.verification_status;
  }
  if (typeof filter.quality_tier === 'string') {
    state.assetQualityTier = filter.quality_tier;
    if (filter.quality_tier === 'tier_s_empirical') {
      state.assetStatusFilter = '';
      const el = document.getElementById('assetStatusFilter');
      if (el) el.value = 'tier_s_empirical';
    }
  }
  if (typeof filter.q === 'string') {
    state.searchQuery = filter.q;
    const input = document.getElementById('globalSearch');
    if (input) input.value = filter.q;
  }
  loadAssets(0);
}

export function toggleBatchMode(forceState = null) {
  const next = forceState === null ? !state.batchMode : Boolean(forceState);
  state.batchMode = next;
  if (!next) {
    state.batchSelectedIds.clear();
  }
  syncBatchUi();
  renderAssetList();
}

function toggleBatchSelection(assetId, forceChecked = null) {
  const isSelected = state.batchSelectedIds.has(assetId);
  const next = forceChecked === null ? !isSelected : Boolean(forceChecked);
  if (next) state.batchSelectedIds.add(assetId);
  else state.batchSelectedIds.delete(assetId);
  renderAssetList();
  syncBatchUi();
}

function syncBatchUi() {
  const pane = document.getElementById('assetListPane');
  const toggleBtn = document.getElementById('batchToggleBtn');
  const listBar = document.getElementById('batchListBar');
  const floatingBar = document.getElementById('batchFloatingBar');
  const selAll = document.getElementById('batchSelectAll');
  const selHint = document.getElementById('batchSelHint');
  const barCount = document.getElementById('batchBarCount');

  pane?.classList.toggle('batch-mode', state.batchMode);
  toggleBtn?.classList.toggle('active', state.batchMode);
  if (toggleBtn) toggleBtn.textContent = state.batchMode ? '退出批量' : '批量整理';
  listBar?.classList.toggle('hidden', !state.batchMode);
  floatingBar?.classList.toggle('hidden', !state.batchMode);

  const count = state.batchSelectedIds.size;
  if (selHint) selHint.textContent = `已选 ${count} 项`;
  if (barCount) barCount.textContent = `已选 ${count} 项`;

  if (selAll) {
    const pageIds = state.assetItems.map((x) => x.asset_id);
    const allChecked = pageIds.length > 0 && pageIds.every((id) => state.batchSelectedIds.has(id));
    selAll.checked = allChecked;
  }

  const disabled = count === 0;
  ['batchStatusSelect', 'batchToFactorBtn', 'batchToMethodBtn', 'batchArchiveBtn', 'batchExportBtn'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.disabled = disabled;
  });
}

async function runBatchAction(payload, successMsg) {
  const ids = Array.from(state.batchSelectedIds);
  if (!ids.length) {
    showToast('请先勾选至少一条因子或方法');
    return;
  }
  try {
    await batchActionAssets({ asset_ids: ids, ...payload });
    showToast(`${successMsg}（共 ${ids.length} 项）`);
    emitToHost('rhub:batchDone', { action: payload.action, count: ids.length, asset_ids: ids });
    state.batchSelectedIds.clear();
    syncBatchUi();
    await loadAssets(state.assetOffset, true);
  } catch (err) {
    showToast(err.message || '批量操作失败');
  }
}

async function runBatchExport() {
  const ids = Array.from(state.batchSelectedIds);
  if (!ids.length) {
    showToast('请先勾选需要导出的条目');
    return;
  }
  try {
    const data = await exportBatchAssets(ids);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `research-hub-batch-${ids.length}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`已导出 ${ids.length} 条结构化 JSON`);
    emitToHost('rhub:batchDone', { action: 'export', count: ids.length, asset_ids: ids });
  } catch (err) {
    showToast(err.message || '批量导出失败');
  }
}

function statusDotClass(a) {
  if (a.verification_status === 'verified') return 'dot-ok';
  if (a.verification_status === 'falsified') return 'dot-danger';
  if (a.verification_status === 'archived') return 'dot-muted';
  if (a.has_v4_rich || a.extractor_type === 'local_mlx' || a.extractor_type === 'llm' || a.verification_status === 'ready_for_test') {
    return 'dot-accent';
  }
  return 'dot-muted';
}

function syncFilterDropdowns(kpi = {}) {
  const classSel = document.getElementById('assetClassSelect');
  if (classSel) {
    const rawList = Array.isArray(kpi.by_asset_class) && kpi.by_asset_class.length
      ? kpi.by_asset_class
      : ASSET_CLASS_ORDER.map((code) => ({ asset_class: code, label: ASSET_CLASS_CN[code], count: null }));
    const curVal = state.assetClass;
    const opts = ['<option value="">资产范围</option>'].concat(
      rawList.map((item) => {
        const code = item.asset_class || item.code || '';
        const label = item.label || cnAssetClass(code);
        const suffix = item.count !== null && item.count !== undefined ? ` (${item.count})` : '';
        return `<option value="${esc(code)}">${esc(label)}${suffix}</option>`;
      })
    );
    classSel.innerHTML = opts.join('');
    if (curVal && Array.from(classSel.options).some((o) => o.value === curVal)) {
      classSel.value = curVal;
    } else if (curVal) {
      // Keep active selection visible even if count is 0 in this category
      const extra = document.createElement('option');
      extra.value = curVal;
      extra.textContent = `${cnAssetClass(curVal)} (0)`;
      classSel.appendChild(extra);
      classSel.value = curVal;
    } else {
      classSel.value = '';
    }
  }

  const freqSel = document.getElementById('assetFreqSelect');
  if (freqSel) {
    const rawFreqs = Array.isArray(kpi.by_freq_bucket) ? kpi.by_freq_bucket : [];
    const byKey = new Map(rawFreqs.map((f) => [f.freq || f.code, f]));
    const ordered = rawFreqs.length
      ? [
          ...FREQ_BUCKET_ORDER.filter((k) => byKey.has(k)).map((k) => byKey.get(k)),
          ...rawFreqs.filter((f) => !FREQ_BUCKET_ORDER.includes(f.freq || f.code)),
        ]
      : FREQ_BUCKET_ORDER.map((code) => ({ freq: code, label: FREQ_BUCKET_CN[code], count: null }));
    const curFreq = state.assetFreq;
    const opts = ['<option value="">频率范围</option>'].concat(
      ordered.map((item) => {
        const code = item.freq || item.code || '';
        const label = item.label || cnFreqBucket(code);
        const suffix = item.count !== null && item.count !== undefined ? ` (${item.count})` : '';
        return `<option value="${esc(code)}">${esc(label)}${suffix}</option>`;
      })
    );
    freqSel.innerHTML = opts.join('');
    if (curFreq && Array.from(freqSel.options).some((o) => o.value === curFreq)) {
      freqSel.value = curFreq;
    } else if (curFreq) {
      const extra = document.createElement('option');
      extra.value = curFreq;
      extra.textContent = `${cnFreqBucket(curFreq)} (0)`;
      freqSel.appendChild(extra);
      freqSel.value = curFreq;
    } else {
      freqSel.value = '';
    }
  }
}

export async function loadAssets(offset = 0, preserveSelection = false, preferredAssetId = null) {
  state.assetOffset = offset;
  const q = (document.getElementById('globalSearch')?.value || state.searchQuery || '').trim();
  state.searchQuery = q;

  try {
    const data = await fetchAssets({
      q,
      category: state.assetCategory,
      asset_class: state.assetClass,
      freq: state.assetFreq,
      domain: state.assetDomain,
      verification_status: state.assetStatusFilter,
      quality_tier: state.assetQualityTier,
      limit: state.assetLimit,
      offset: state.assetOffset,
    });

    state.assetTotal = data.total || 0;
    state.assetItems = data.items || [];
    const kpi = data.kpi || data.summary || {};

    const fcEl = document.getElementById('factorCatCount');
    const mcEl = document.getElementById('methodCatCount');
    if (fcEl) fcEl.textContent = `(${kpi.factor_count ?? 0})`;
    if (mcEl) mcEl.textContent = `(${kpi.methodology_count ?? 0})`;

    syncFilterDropdowns(kpi);

    const countEl = document.getElementById('assetCountText');
    if (countEl) countEl.textContent = `共 ${state.assetTotal} 条`;
    const prevBtn = document.getElementById('assetPrevBtn');
    const nextBtn = document.getElementById('assetNextBtn');
    if (prevBtn) prevBtn.disabled = state.assetOffset <= 0;
    if (nextBtn) nextBtn.disabled = state.assetOffset + state.assetLimit >= state.assetTotal;

    renderAssetList();
    syncBatchUi();

    if (preferredAssetId) {
      await selectAsset(preferredAssetId);
      return;
    }

    if (!state.assetItems.length) {
      const otherCatLabel = state.assetCategory === 'factor' ? '方法论' : '具体因子';
      document.getElementById('assetReadingPane').innerHTML = `<div class="empty-state">可切换至「${otherCatLabel}」或调整上方筛选条件。</div>`;
      return;
    }

    if (!preserveSelection || !state.assetItems.some((x) => x.asset_id === state.selectedAssetId)) {
      await selectAsset(state.assetItems[0].asset_id);
    } else if (state.selectedAssetId) {
      await selectAsset(state.selectedAssetId);
    }
  } catch (err) {
    document.getElementById('assetList').innerHTML = `<div class="error-state">${esc(err.message || '加载失败')}</div>`;
  }
}

function renderAssetList() {
  const listEl = document.getElementById('assetList');
  if (!listEl) return;

  if (!state.assetItems.length) {
    listEl.innerHTML = '<div class="empty-state" style="padding:44px 16px">当前分类暂无符合条件的条目</div>';
    return;
  }

  listEl.innerHTML = state.assetItems
    .map((a) => {
      const freqLabel = a.freq_bucket
        ? cnFreqBucket(a.freq_bucket).replace(' / Tick', '')
        : a.horizon_and_freq && a.horizon_and_freq !== 'unknown'
          ? cnFreq(a.horizon_and_freq)
          : a.asset_category === 'methodology'
            ? cnSubtype(a.methodology_subtype, a.domain)
            : cnSubtype(a.factor_subtype, a.domain);
      const primaryAssetClass =
        Array.isArray(a.asset_classes) && a.asset_classes.length
          ? cnAssetClass(a.asset_classes[0])
          : a.is_asset_agnostic
            ? '跨资产通用'
            : (a.target_assets || []).slice(0, 1).map(cnAsset).filter(Boolean).join('') || '特定资产';
      const metaLine = [freqLabel, primaryAssetClass].filter(Boolean).join(' · ');
      const checked = state.batchSelectedIds.has(a.asset_id);
      const selected = state.selectedAssetId === a.asset_id;
      return `
        <div class="list-item ${selected ? 'selected' : ''} ${checked ? 'batch-checked' : ''}" data-id="${esc(a.asset_id)}">
          <div class="li-check-wrap">
            <input type="checkbox" class="li-checkbox" ${checked ? 'checked' : ''} aria-label="选择 ${esc(a.title)}" />
          </div>
          <div class="li-body">
            <div class="li-title">${esc(a.title)}</div>
            <div class="li-meta">
              <span class="li-meta-text">${esc(metaLine)}</span>
              <span class="dot ${statusDotClass(a)}" title="${esc(cnStatus(a.verification_status))}"></span>
            </div>
          </div>
        </div>
      `;
    })
    .join('');
}

function assetPage(dir) {
  const next = Math.max(0, state.assetOffset + dir * state.assetLimit);
  if (next < state.assetTotal) loadAssets(next);
}

export async function selectAsset(assetId) {
  state.selectedAssetId = assetId;
  state.openPdfIndex = null;
  document.querySelectorAll('#assetList .list-item').forEach((el) => {
    el.classList.toggle('selected', el.dataset.id === assetId);
  });

  try {
    const a = await fetchAssetDetail(assetId);
    state.selectedAsset = a;
    renderAssetReading(a);
    emitToHost('rhub:selectAsset', {
      asset_id: a.asset_id,
      title: a.title,
      asset_category: a.asset_category,
      verification_status: a.verification_status,
    });
    if (typeof callbacks.onSyncHash === 'function') {
      callbacks.onSyncHash();
    }
  } catch (err) {
    document.getElementById('assetReadingPane').innerHTML = `<div class="error-state">${esc(err.message || '加载详情失败')}</div>`;
  }
}

function getPrimarySource(asset) {
  const quotes = (asset && asset.evidence_quotes) || [];
  if (!quotes.length) return null;
  if (quotes[0] && quotes[0].raw_id) return quotes[0];
  return quotes.find((eq) => eq && eq.raw_id) || null;
}

function cleanProseEscapes(text) {
  return String(text || '').replace(/\\%/g, '%');
}

function stripLeadingStepNumber(text) {
  return cleanProseEscapes(text).replace(/^\s*(?:第?\s*\d+\s*[步\.、\)\:：]\s*)+/, '').trim();
}

function dedupeFigures(figs) {
  const out = [];
  const seen = new Set();
  for (const fig of figs || []) {
    if (!fig || !fig.rel_path) continue;
    const key = `${fig.pdf_page || ''}|${fig.width || ''}|${fig.height || ''}|${(fig.caption || '').trim()}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(fig);
  }
  return out;
}

function renderAssetReading(a) {
  const rationale =
    a.hypothesis_rationale ||
    (a.phenomenon_or_factor && a.phenomenon_or_factor !== a.core_hypothesis ? a.phenomenon_or_factor : '');
  const dirText = a.expected_direction ? cnDirection(a.expected_direction) : '';

  const methodIntro = cleanProseEscapes(a.method_overview || a.summary || '');
  let formulaHtml = '';
  if (a.formula_latex) {
    formulaHtml = `<div class="math-display-box" data-katex-display="${esc(a.formula_latex)}">${esc(a.formula_latex)}</div>`;
  } else if (a.formula_or_logic) {
    if (looksLikeLatex(a.formula_or_logic)) {
      formulaHtml = `<div class="math-display-box" data-katex-display="${esc(a.formula_or_logic)}">${esc(a.formula_or_logic)}</div>`;
    } else {
      formulaHtml = `<div class="formula-fallback">${esc(cleanProseEscapes(a.formula_or_logic))}</div>`;
    }
  }

  const indExps = a.indicator_explanations || [];
  const indTableHtml = indExps.length
    ? `
      <h3 class="academic-h3">核心符号与指标释义</h3>
      <table class="three-line">
        <thead><tr><th>符号 / 指标</th><th>定义与经济含义</th></tr></thead>
        <tbody>
          ${indExps
            .map((item) => {
              const symHtml = item.symbol
                ? looksLikeLatex(item.symbol) || /^[a-zA-Z0-9_^{}\\(),+-]+$/.test(item.symbol)
                  ? `<span data-katex-inline="${esc(item.symbol)}">${esc(item.symbol)}</span>`
                  : esc(item.symbol)
                : '';
              const label = [symHtml, item.name ? esc(item.name) : ''].filter(Boolean).join('　');
              const descRaw = item.explanation || item.formula_or_desc || item.desc || item.meaning || '';
              const unitRaw = item.unit_or_freq ? `（${item.unit_or_freq}）` : '';
              return `<tr><td class="sym-cell">${label || '—'}</td><td>${esc(cleanProseEscapes(descRaw))}${esc(unitRaw)}</td></tr>`;
            })
            .join('')}
        </tbody>
      </table>
    `
    : '';

  const stepsHtml = (a.construction_steps || []).length
    ? `
      <h3 class="academic-h3">构造与测算步骤</h3>
      <ol class="steps-list">
        ${a.construction_steps.map((st) => `<li>${esc(stripLeadingStepNumber(st))}</li>`).join('')}
      </ol>
    `
    : '';

  const empParts = [];
  if (a.empirical_summary) empParts.push(cleanProseEscapes(a.empirical_summary));
  if (a.empirical_sample_period || a.empirical_universe) {
    const metaSentence =
      [
        a.empirical_sample_period ? `原文样本区间为 ${a.empirical_sample_period}` : '',
        a.empirical_universe ? `测试标的覆盖 ${a.empirical_universe}` : '',
      ]
        .filter(Boolean)
        .join('，') + '。';
    empParts.push(metaSentence);
  }
  if (!empParts.length && a.validation_method) {
    empParts.push(a.validation_method);
  }

  const metrics = a.empirical_metrics || [];
  const hasBench = metrics.some((m) => m.benchmark_or_group || m.benchmark);
  const hasPeriod = metrics.some((m) => m.period);
  const hasNote = metrics.some((m) => m.note);
  const metricsTableHtml = metrics.length
    ? `
      <table class="three-line">
        <thead>
          <tr>
            <th>实证指标</th>
            <th class="num">检验数值</th>
            ${hasBench ? '<th class="num">基准 / 样本分组</th>' : ''}
            ${hasPeriod ? '<th class="num">样本区间</th>' : ''}
            ${hasNote ? '<th>说明</th>' : ''}
          </tr>
        </thead>
        <tbody>
          ${metrics
            .map(
              (m) => `
            <tr>
              <td>${esc(m.metric_name || m.metric || m.name || '—')}</td>
              <td class="num"><strong>${esc(m.value)}</strong></td>
              ${hasBench ? `<td class="num">${esc(m.benchmark_or_group || m.benchmark || '—')}</td>` : ''}
              ${hasPeriod ? `<td class="num">${esc(m.period || '—')}</td>` : ''}
              ${hasNote ? `<td>${esc(cleanProseEscapes(m.note || ''))}</td>` : ''}
            </tr>
          `
            )
            .join('')}
        </tbody>
      </table>
    `
    : '';

  const figs = dedupeFigures(a.empirical_figures || []);
  const figuresHtml = figs.length
    ? `
      <div class="figures-gallery">
        ${figs
          .map((fig) => {
            const imgUrl = curatedFileUrl(fig.rel_path);
            const pgTxt = fig.pdf_page
              ? `原报告第 ${fig.pdf_page} 页`
              : fig.report_page
                ? `第 ${fig.report_page} 页`
                : '';
            const cap = [fig.caption, pgTxt].filter(Boolean).join(' · ');
            return `
              <figure class="empirical-fig">
                <img class="empirical-fig-img" src="${esc(imgUrl)}" data-cap="${esc(cap)}" alt="${esc(cap || '原文实证图表')}" loading="lazy" />
                ${cap ? `<figcaption>${esc(cap)}</figcaption>` : ''}
              </figure>
            `;
          })
          .join('')}
      </div>
    `
    : '';

  const cnAssetsList = (a.target_assets || []).map(cnAsset).filter(Boolean);
  const marketSentence = a.is_asset_agnostic
    ? '无特定资产限制，属于可跨资产迁移验证的通用方法论。'
    : cnAssetsList.length
      ? `原研报主要面向${cnAssetsList.join('、')}。`
      : '适用资产范围详见原文说明。';
  const regimeProse = a.applicable_markets_and_regimes || a.applicable_regime || '';
  const freqNote =
    a.horizon_and_freq && a.horizon_and_freq !== 'unknown'
      ? `典型观察与调仓周期为${cnFreq(a.horizon_and_freq)}。`
      : '';

  const quotes = a.evidence_quotes || [];
  const mergeHint =
    a.source_report_count > 1 ? `已融合 ${a.source_report_count} 篇研报证据` : `共 ${quotes.length} 处来源`;
  const sourcesHtml = quotes.length
    ? quotes
        .map((eq, idx) => {
          const pg = eq.pdf_page || eq.report_page || '';
          const metaLine = [eq.author_or_org, (eq.publish_datetime || '').slice(0, 10), pg ? `第 ${pg} 页` : '']
            .filter(Boolean)
            .join(' · ');
          const isOpen = state.openPdfIndex === idx;
          let inlinePdf = '';
          if (isOpen && eq.raw_id) {
            const isPdf =
              (eq.file_ext || '').toLowerCase() === 'pdf' ||
              String(eq.raw_rel_path || '')
                .toLowerCase()
                .endsWith('.pdf');
            const src = rawFileUrl(eq.raw_id, isPdf && pg ? pg : null);
            inlinePdf = `<div class="inline-pdf-wrap"><iframe src="${esc(src)}" title="原文预览"></iframe></div>`;
          }
          return `
            <div class="source-ref-row">
              <div class="source-ref-head">
                <div>
                  <div class="source-ref-name">${esc(eq.title || '原始研报')}</div>
                  ${metaLine ? `<div class="source-ref-meta">${esc(metaLine)}</div>` : ''}
                </div>
                ${
                  eq.raw_id
                    ? `<button class="subtle-btn inline-pdf-toggle" type="button" data-idx="${idx}">${
                        isOpen ? '收起原文' : `打开原文 PDF${pg ? ` 第 ${esc(pg)} 页` : ''}`
                      }</button>`
                    : ''
                }
              </div>
              ${
                eq.quote
                  ? `<details style="margin-top:8px"><summary style="cursor:pointer;font-size:13px;color:var(--faint)">查看原文摘录</summary><blockquote class="appendix-quote">${esc(eq.quote)}</blockquote></details>`
                  : ''
              }
              ${inlinePdf}
            </div>
          `;
        })
        .join('')
    : '<div style="font-size:13.5px;color:var(--faint)">暂无登记来源研报。</div>';

  const reproRows = (a.reproduction_data_spec || [])
    .map((d) => {
      const av =
        d.local_availability === 'available_in_hub'
          ? '<span class="avail-ok">● 本地已有</span>'
          : d.local_availability === 'partial'
            ? '<span class="avail-partial">◐ 部分具备</span>'
            : '<span class="avail-ext">○ 待外部准备</span>';
      return `
        <tr>
          <td>${esc(d.data_name)}${d.notes ? `<div style="font-size:12.5px;color:var(--faint)">${esc(d.notes)}</div>` : ''}</td>
          <td>${esc(cnFreq(d.frequency) || '—')}</td>
          <td style="font-family:var(--font-mono);font-size:12.5px">${esc((d.required_fields || []).join(', ') || '—')}</td>
          <td>${av}</td>
        </tr>
      `;
    })
    .join('');
  const pct = Math.round((a.data_readiness_score || 0) * 100);

  const isMethod = a.asset_category === 'methodology';
  const kickerSub = isMethod
    ? cnSubtype(a.methodology_subtype, a.domain)
    : cnSubtype(a.factor_subtype, a.domain);
  const kickerText = `${isMethod ? '研究方法论' : '具体因子'} · ${kickerSub}`;
  const tierLabel = cnQualityTier(a.quality_tier);
  const tierBadgeHtml = tierLabel
    ? `<span class="quality-tier-tag ${a.quality_tier === 'tier_s_empirical' ? 'tier-s' : 'tier-a'}">${esc(tierLabel)}</span>`
    : '';
  const switchCatTarget = isMethod ? 'factor' : 'methodology';
  const switchCatLabel = isMethod ? '转至具体因子' : '转至方法论';

  const primarySrc = getPrimarySource(a);
  const hasPrimarySrc = Boolean(primarySrc && primarySrc.raw_id);
  const primaryIsPdf =
    hasPrimarySrc &&
    ((primarySrc.file_ext || '').toLowerCase() === 'pdf' ||
      String(primarySrc.raw_rel_path || '')
        .toLowerCase()
        .endsWith('.pdf'));
  const primaryBtnTitle = !hasPrimarySrc
    ? '无关联原件'
    : primaryIsPdf
      ? `在新标签页打开原研报 PDF（第 ${primarySrc.pdf_page || 1} 页）`
      : '在「原始资料」中打开完整原文';

  const downloadHref = exportAssetUrl(a.asset_id);
  const pane = document.getElementById('assetReadingPane');
  pane.innerHTML = `
    <article class="reading-inner" id="academicArticle">
      <header class="paper-head">
        <div style="min-width:0">
          <div class="paper-kicker"><span>${esc(kickerText)}</span>${tierBadgeHtml}</div>
          <h1 class="paper-title">${esc(a.title)}</h1>
          ${a.subtitle ? `<p class="paper-subtitle">${esc(a.subtitle)}</p>` : ''}
        </div>
        <div class="paper-controls">
          <button class="primary-subtle-btn" id="openOriginalBtn" type="button" ${hasPrimarySrc ? '' : 'disabled'} title="${esc(primaryBtnTitle)}">查看原文</button>
          <select class="status-select" id="assetStatusSelect" aria-label="验证状态">
            <option value="untested" ${a.verification_status === 'untested' ? 'selected' : ''}>未测试</option>
            <option value="ready_for_test" ${a.verification_status === 'ready_for_test' ? 'selected' : ''}>可开测</option>
            <option value="verified" ${a.verification_status === 'verified' ? 'selected' : ''}>已验证</option>
            <option value="falsified" ${a.verification_status === 'falsified' ? 'selected' : ''}>已证伪</option>
            <option value="archived" ${a.verification_status === 'archived' ? 'selected' : ''}>已归档</option>
          </select>
          <div class="menu-wrap">
            <button class="subtle-btn" id="exportMenuBtn" type="button">导出 ▾</button>
            <div class="dropdown-menu hidden" id="exportMenu">
              <button class="dropdown-item" id="copyJsonMenuItem" type="button">复制结构化 JSON</button>
              <a class="dropdown-item" href="${esc(downloadHref)}" download>下载迁移包 (.json)</a>
              <div class="dropdown-divider"></div>
              <button class="dropdown-item" id="quickReclassifyBtn" type="button" data-target="${switchCatTarget}">${switchCatLabel}</button>
            </div>
          </div>
        </div>
      </header>

      <section class="academic-section">
        <h2 class="academic-h2">一、核心假设</h2>
        <div class="hypothesis-lead">${esc(a.core_hypothesis)}</div>
        ${rationale ? `<p class="prose">${esc(rationale)}</p>` : ''}
        ${dirText ? `<p class="prose-secondary">预期影响方向：${esc(dirText)}。</p>` : ''}
      </section>

      <section class="academic-section">
        <h2 class="academic-h2">二、方法与指标定义</h2>
        ${methodIntro ? `<p class="prose">${esc(methodIntro)}</p>` : ''}
        ${formulaHtml}
        ${indTableHtml}
        ${stepsHtml}
        ${!methodIntro && !formulaHtml && !indTableHtml && !stepsHtml ? '<p class="prose-secondary">该方法以定性逻辑为主，详见原文出处与推导说明。</p>' : ''}
      </section>

      <section class="academic-section">
        <h2 class="academic-h2">三、原文实证分析与证明材料</h2>
        ${empParts.map((t) => `<p class="prose">${esc(t)}</p>`).join('')}
        ${metricsTableHtml}
        ${figuresHtml}
      </section>

      <section class="academic-section">
        <h2 class="academic-h2">四、适用市场与结构</h2>
        <p class="prose">${esc(marketSentence)}${esc(freqNote)}</p>
        ${regimeProse ? `<p class="prose">${esc(regimeProse)}</p>` : ''}
        ${a.failure_conditions ? `<p class="prose-secondary">边界前提与失效情形：${esc(a.failure_conditions)}</p>` : ''}
      </section>

      <footer class="appendix-zone">
        <div class="appendix-title">
          <span>附录 · 来源研报与复现资料</span>
          <span style="font-weight:400;color:var(--faint)">${esc(mergeHint)}</span>
        </div>

        ${sourcesHtml}

        <details class="appendix-fold">
          <summary>复现所需数据清单（本地就绪度 ${pct}%）</summary>
          <div class="fold-content">
            ${
              reproRows
                ? `<table class="three-line" style="font-size:13.5px;margin:0"><thead><tr><th>数据名称</th><th>频率</th><th>字段 / 代码</th><th>本地状态</th></tr></thead><tbody>${reproRows}</tbody></table>`
                : '<p style="font-size:13.5px;color:var(--faint);margin:0">尚未列出显式数据清单，可结合原研报核对输入口径。</p>'
            }
          </div>
        </details>

        <details class="appendix-fold">
          <summary>研究笔记与结构化迁移信息</summary>
          <div class="fold-content">
            <input class="note-input" id="assetNoteInput" value="${esc(a.verification_note || '')}" placeholder="记录你的复现观察、回测结论或证伪原因（回车保存）…" />
            <div style="display:flex;gap:10px;align-items:center;margin-top:14px;flex-wrap:wrap">
              <button class="subtle-btn" id="copyJsonAppendixBtn" type="button">复制完整 JSON</button>
              <a class="subtle-btn" href="${esc(downloadHref)}" download>下载迁移 JSON</a>
              <span style="font-size:12.5px;color:var(--faint);margin-left:auto;font-family:var(--font-mono)">${esc(a.asset_id)}</span>
            </div>
          </div>
        </details>
      </footer>
    </article>
  `;

  bindArticleEvents(a);
  renderAllMath(document.getElementById('academicArticle'));
  pane.scrollTop = 0;
}

function bindArticleEvents(a) {
  document.getElementById('openOriginalBtn')?.addEventListener('click', () => {
    const src = getPrimarySource(a);
    if (!src || !src.raw_id) {
      showToast('该条目暂无关联原件');
      return;
    }
    const isPdf =
      (src.file_ext || '').toLowerCase() === 'pdf' ||
      String(src.raw_rel_path || '')
        .toLowerCase()
        .endsWith('.pdf');
    if (isPdf) {
      window.open(rawFileUrl(src.raw_id, src.pdf_page || 1), '_blank', 'noopener');
    } else if (typeof callbacks.onJumpToRaw === 'function') {
      callbacks.onJumpToRaw(src.raw_id);
    }
  });

  document.getElementById('assetStatusSelect')?.addEventListener('change', async (e) => {
    const nextStatus = e.target.value;
    try {
      const updated = await patchAsset(a.asset_id, { verification_status: nextStatus });
      state.selectedAsset = updated.asset || updated;
      showToast(`已更新状态为「${cnStatus(nextStatus)}」`);
      loadAssets(state.assetOffset, true);
    } catch (err) {
      showToast(err.message || '状态更新失败');
    }
  });

  document.getElementById('exportMenuBtn')?.addEventListener('click', (e) => {
    e.stopPropagation();
    document.getElementById('exportMenu')?.classList.toggle('hidden');
  });

  const copyHandler = async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(state.selectedAsset || a, null, 2));
      showToast('已复制标准结构化 JSON');
    } catch {
      showToast('请点击“下载迁移包”保存 JSON');
    }
  };
  document.getElementById('copyJsonMenuItem')?.addEventListener('click', copyHandler);
  document.getElementById('copyJsonAppendixBtn')?.addEventListener('click', copyHandler);

  document.getElementById('quickReclassifyBtn')?.addEventListener('click', async (e) => {
    const target = e.currentTarget.dataset.target;
    try {
      await patchAsset(a.asset_id, { asset_category: target });
      showToast(target === 'methodology' ? '已纠偏至「方法论」' : '已纠偏至「具体因子」');
      await loadAssets(state.assetOffset, false);
    } catch (err) {
      showToast(err.message || '分类纠偏失败');
    }
  });

  const noteInput = document.getElementById('assetNoteInput');
  if (noteInput) {
    let lastSaved = a.verification_note || '';
    const saveNote = async () => {
      const val = noteInput.value.trim();
      if (val === lastSaved) return;
      try {
        const updated = await patchAsset(a.asset_id, { verification_note: val });
        lastSaved = val;
        state.selectedAsset = updated.asset || updated;
        showToast('研究笔记已保存');
      } catch (err) {
        showToast(err.message || '笔记保存失败');
      }
    };
    noteInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') saveNote();
    });
    noteInput.addEventListener('blur', saveNote);
  }

  document.querySelectorAll('.inline-pdf-toggle').forEach((btn) => {
    btn.addEventListener('click', () => {
      const idx = Number(btn.dataset.idx);
      state.openPdfIndex = state.openPdfIndex === idx ? null : idx;
      if (state.selectedAsset) renderAssetReading(state.selectedAsset);
    });
  });

  document.querySelectorAll('.empirical-fig-img').forEach((img) => {
    img.addEventListener('click', () => {
      if (typeof callbacks.onOpenLightbox === 'function') {
        callbacks.onOpenLightbox(img.src, img.dataset.cap || '');
      }
    });
  });
}
