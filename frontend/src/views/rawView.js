/**
 * View 2: 原始资料 (Quiet Two-Column Document Reader)
 * Supports PDF / Markdown / TXT / JSON / JSONL / CSV / HTML / Image + macOS Open & Finder Reveal.
 */

import {
  apiUrl,
  fetchRawDetail,
  fetchRawList,
  fetchRawPreview,
  rawFileUrl,
  rawSystemAction,
} from '../api.js';
import { cnRawType, esc, fmtBytes, showToast, state } from '../state.js';

export function initRawView() {
  document.querySelectorAll('#rawCatStrip .cat-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      setRawType(btn.dataset.type || '');
    });
  });

  document.getElementById('rawPrevBtn')?.addEventListener('click', () => rawPage(-1));
  document.getElementById('rawNextBtn')?.addEventListener('click', () => rawPage(1));

  document.getElementById('rawList')?.addEventListener('click', (e) => {
    const item = e.target.closest('.list-item');
    if (item && item.dataset.id) {
      selectRaw(item.dataset.id);
    }
  });
}

export function setRawType(t) {
  state.rawType = t;
  document.querySelectorAll('#rawCatStrip .cat-tab').forEach((b) => {
    b.classList.toggle('active', (b.dataset.type || '') === t);
  });
  loadRaw(0);
}

export async function loadRaw(offset = 0, skipAutoSelect = false) {
  state.rawOffset = offset;
  state.rawLoaded = true;
  const q = (document.getElementById('globalSearch')?.value || state.searchQuery || '').trim();

  try {
    const data = await fetchRawList({
      q,
      source_type: state.rawType,
      limit: state.rawLimit,
      offset: state.rawOffset,
    });
    state.rawTotal = data.total || 0;
    state.rawItems = data.items || [];

    const countEl = document.getElementById('rawCountText');
    if (countEl) countEl.textContent = `共 ${state.rawTotal.toLocaleString()} 篇`;
    const prevBtn = document.getElementById('rawPrevBtn');
    const nextBtn = document.getElementById('rawNextBtn');
    if (prevBtn) prevBtn.disabled = state.rawOffset <= 0;
    if (nextBtn) nextBtn.disabled = state.rawOffset + state.rawLimit >= state.rawTotal;

    const listEl = document.getElementById('rawList');
    if (!state.rawItems.length) {
      listEl.innerHTML = '<div class="empty-state" style="padding:44px 16px">未找到匹配的原始资料</div>';
      document.getElementById('rawReadingPane').innerHTML = '<div class="empty-state">尝试更换分类或搜索词。</div>';
      return;
    }

    listEl.innerHTML = state.rawItems
      .map((it) => {
        const sub = [it.source_name, it.publish_date || '无日期'].filter(Boolean).join(' · ');
        return `
          <div class="list-item ${state.selectedRawId === it.raw_id ? 'selected' : ''}" data-id="${esc(it.raw_id)}">
            <div class="li-body">
              <div class="li-title">${esc(it.title)}</div>
              <div class="li-meta">
                <span class="li-meta-text">${esc(sub)}</span>
                <span>${fmtBytes(it.byte_length)}</span>
              </div>
            </div>
          </div>
        `;
      })
      .join('');

    if (!skipAutoSelect && (!state.selectedRawId || !state.rawItems.some((x) => x.raw_id === state.selectedRawId))) {
      await selectRaw(state.rawItems[0].raw_id);
    }
  } catch (err) {
    document.getElementById('rawList').innerHTML = `<div class="error-state">${esc(err.message || '加载失败')}</div>`;
  }
}

function rawPage(dir) {
  const next = Math.max(0, state.rawOffset + dir * state.rawLimit);
  if (next < state.rawTotal) loadRaw(next);
}

async function buildFallbackPreview(d) {
  const ext = String(d.file_ext || '').toLowerCase().replace(/^\./, '');
  const fileUrl = rawFileUrl(d.raw_id);

  if (ext === 'pdf') return { kind: 'pdf', file_url: fileUrl };
  if (['png', 'jpg', 'jpeg', 'webp', 'gif'].includes(ext)) return { kind: 'image', file_url: fileUrl };

  if (['txt', 'md', 'markdown', 'json', 'jsonl', 'csv', 'html', 'htm'].includes(ext)) {
    try {
      const res = await fetch(fileUrl);
      if (!res.ok) return { kind: 'unsupported', message: `无法预览原件 (${res.status})` };
      const text = await res.text();
      if (ext === 'html' || ext === 'htm') return { kind: 'html', content: text };
      if (ext === 'json' || ext === 'jsonl') return { kind: 'json', content: text.slice(0, 120000) };
      if (ext === 'csv') {
        const lines = text.split(/\r?\n/).filter(Boolean);
        const headers = (lines[0] || '').split(',');
        const rows = lines.slice(1, 101).map((ln) => ln.split(','));
        return { kind: 'csv', headers, rows, truncated: lines.length > 101 };
      }
      return { kind: 'text', content: text.slice(0, 120000) };
    } catch {
      return { kind: 'unsupported', message: '无法直接预览该文件，请点击右上角“系统打开”。' };
    }
  }
  return { kind: 'unsupported', message: '该格式暂不支持内嵌预览，请点击右上角“系统打开”或“Finder”查看原件。' };
}

export async function selectRaw(rawId) {
  state.selectedRawId = rawId;
  document.querySelectorAll('#rawList .list-item').forEach((el) => {
    el.classList.toggle('selected', el.dataset.id === rawId);
  });

  const pane = document.getElementById('rawReadingPane');
  try {
    const [d, previewRes] = await Promise.all([fetchRawDetail(rawId), fetchRawPreview(rawId)]);
    const p = previewRes || (await buildFallbackPreview(d));

    const metaStr = [
      cnRawType(d.source_type),
      d.source_name,
      d.author_or_org,
      d.publish_datetime || d.publish_date || '日期未标',
      fmtBytes(d.byte_length),
    ]
      .filter(Boolean)
      .join(' · ');

    const resolveMediaUrl = (u) => {
      if (!u) return rawFileUrl(d.raw_id);
      if (/^https?:\/\//i.test(u)) return u;
      return apiUrl(u);
    };

    let bodyHtml = '';
    let isWide = false;
    if (p.kind === 'pdf') {
      isWide = true;
      bodyHtml = `<iframe class="raw-pdf-frame" src="${esc(resolveMediaUrl(p.file_url))}" title="${esc(d.title)}"></iframe>`;
    } else if (p.kind === 'image') {
      bodyHtml = `<img src="${esc(resolveMediaUrl(p.file_url))}" alt="${esc(d.title)}" style="max-width:100%;border-radius:8px;margin-top:20px;border:1px solid var(--line)" />`;
    } else if (p.kind === 'html') {
      isWide = true;
      bodyHtml = `<iframe class="raw-pdf-frame" sandbox="" srcdoc="${esc(p.content)}" title="${esc(d.title)}"></iframe>`;
    } else if (p.kind === 'csv') {
      isWide = true;
      const ths = (p.headers || []).map((h) => `<th>${esc(h)}</th>`).join('');
      const trs = (p.rows || []).map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join('')}</tr>`).join('');
      bodyHtml = `
        <div style="overflow-x:auto;margin-top:20px">
          <table class="three-line" style="font-size:13.5px"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table>
        </div>
        ${p.truncated ? '<p style="font-size:13px;color:var(--muted);margin-top:12px">已展示前 100 行，点击右上角“系统打开”查看完整表格。</p>' : ''}
      `;
    } else if (p.kind === 'json') {
      bodyHtml = `<pre class="raw-code">${esc(p.content)}</pre>`;
    } else if (p.kind === 'text') {
      bodyHtml = `<div class="raw-prose">${esc(p.content)}</div>`;
    } else {
      bodyHtml = `<div class="empty-state">${esc(p.message || '暂不支持直接预览')}</div>`;
    }

    pane.innerHTML = `
      <article class="reading-inner ${isWide ? 'wide' : ''}">
        <header class="paper-head">
          <div style="min-width:0">
            <h1 class="paper-title" style="font-size:22px">${esc(d.title)}</h1>
            <p class="paper-subtitle" style="font-size:13.5px">${esc(metaStr)}</p>
          </div>
          <div class="paper-controls">
            <button class="text-btn" id="rawOpenBtn" type="button" style="font-size:13.5px">系统打开</button>
            <span class="select-sep">·</span>
            <button class="text-btn" id="rawRevealBtn" type="button" style="font-size:13.5px">Finder</button>
            <span class="select-sep">·</span>
            <a class="text-btn" href="${esc(rawFileUrl(d.raw_id))}" target="_blank" rel="noopener" style="font-size:13.5px;text-decoration:none">下载</a>
          </div>
        </header>
        ${bodyHtml}
      </article>
    `;

    document.getElementById('rawOpenBtn')?.addEventListener('click', () => handleRawAction(d.raw_id, 'open'));
    document.getElementById('rawRevealBtn')?.addEventListener('click', () => handleRawAction(d.raw_id, 'reveal'));
    pane.scrollTop = 0;
  } catch (err) {
    pane.innerHTML = `<div class="error-state">${esc(err.message || '加载原始资料失败')}</div>`;
  }
}

async function handleRawAction(rawId, action) {
  try {
    await rawSystemAction(rawId, action);
    showToast(action === 'reveal' ? '已在 Finder 中定位原件' : '已使用系统默认应用打开');
  } catch (err) {
    showToast(err.message || '操作失败');
  }
}
