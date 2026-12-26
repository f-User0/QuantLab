/**
 * Application Entrypoint — Research Hub Independent SPA (Iteration v6)
 * Orchestrates navigation, debounced global search, URL hash sync,
 * keyboard navigation, theme switching, lightbox, and flexible embed messaging.
 */

import {
  applyEmbedClasses,
  bindHostMessageListener,
  emitToHost,
  parseEmbedConfig,
} from './embed.js';
import { renderAllMath } from './math.js';
import { state } from './state.js';
import {
  applyExternalFilter,
  initAssetsView,
  loadAssets,
  selectAsset,
  setAssetCategory,
} from './views/assetsView.js';
import {
  initChartsView,
  loadChartsTab,
  renderActiveCurve,
  renderOverviewCharts,
} from './views/chartsView.js';
import { loadApiDocsTab } from './views/apiDocsView.js';
import { loadPromptsTab } from './views/promptsView.js';
import { initRawView, loadRaw, selectRaw } from './views/rawView.js';

const VALID_TABS = ['assets', 'raw', 'charts', 'prompts', 'api'];
let searchDebounceTimer = null;

function setTheme(theme) {
  const next = theme === 'dark' ? 'dark' : 'light';
  document.documentElement.setAttribute('data-theme', next);
  try {
    localStorage.setItem('rhub_theme', next);
  } catch {
    // Ignore storage restriction inside sandboxed iframe
  }
  const icon = document.getElementById('themeIcon');
  if (icon) {
    icon.innerHTML =
      next === 'dark'
        ? '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>'
        : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
  }
  if (state.tab === 'charts' && state.chartsLoaded) {
    renderActiveCurve();
    renderOverviewCharts();
  }
}

function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme');
  setTheme(cur === 'dark' ? 'light' : 'dark');
}

function openLightbox(src, caption) {
  const img = document.getElementById('lightboxImg');
  const cap = document.getElementById('lightboxCap');
  const box = document.getElementById('lightbox');
  if (!img || !box) return;
  img.src = src;
  if (cap) cap.textContent = caption || '';
  box.classList.remove('hidden');
}

function closeLightbox() {
  const box = document.getElementById('lightbox');
  const img = document.getElementById('lightboxImg');
  if (box) box.classList.add('hidden');
  if (img) img.src = '';
}

function syncUrlHash() {
  try {
    let hash = `#${state.tab}`;
    if (state.tab === 'assets') {
      hash = `#assets/${state.assetCategory}${state.selectedAssetId ? `/${encodeURIComponent(state.selectedAssetId)}` : ''}`;
    }
    if (window.location.hash !== hash) {
      window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}${hash}`);
    }
  } catch {
    // Ignore history API restrictions in sandboxed embeds
  }
}

function parseHashRoute() {
  const raw = (window.location.hash || '').replace(/^#/, '').trim();
  if (!raw) return null;
  const parts = raw.split('/').filter(Boolean);
  const tab = parts[0];
  if (!VALID_TABS.includes(tab)) return null;
  return {
    tab,
    category: parts[1] === 'factor' || parts[1] === 'methodology' ? parts[1] : null,
    assetId: parts[2] ? decodeURIComponent(parts[2]) : null,
  };
}

function switchTab(name, { silentHash = false } = {}) {
  const target = VALID_TABS.includes(name) ? name : 'assets';
  state.tab = target;

  document.querySelectorAll('.nav-link').forEach((b) => {
    b.classList.toggle('active', b.dataset.tab === target);
  });
  VALID_TABS.forEach((t) => {
    document.getElementById(`view-${t}`)?.classList.toggle('hidden', t !== target);
  });

  const searchEl = document.getElementById('globalSearch');
  if (searchEl) {
    searchEl.placeholder = target === 'raw' ? '全文检索原始资料…' : '搜索具体因子、方法论或实证…';
  }

  if (target === 'raw' && !state.rawLoaded) loadRaw(0);
  if (target === 'charts' && !state.chartsLoaded) loadChartsTab();
  if (target === 'prompts' && !state.promptsLoaded) loadPromptsTab();
  if (target === 'api' && !state.apiSchemaLoaded) loadApiDocsTab();

  if (!silentHash) syncUrlHash();
  emitToHost('rhub:navigateDone', { view: target, category: state.assetCategory });
}

async function jumpToRawDocument(rawId) {
  state.selectedRawId = rawId;
  switchTab('raw');
  if (!state.rawLoaded) {
    await loadRaw(0, true);
  }
  await selectRaw(rawId);
}

function jumpToDomain(domain) {
  switchTab('assets');
  state.assetDomain = domain || '';
  loadAssets(0);
}

function triggerGlobalSearch() {
  const q = (document.getElementById('globalSearch')?.value || '').trim();
  state.searchQuery = q;
  if (state.tab === 'raw') {
    loadRaw(0);
  } else {
    if (state.tab !== 'assets') switchTab('assets');
    loadAssets(0);
  }
}

function bindGlobalEvents() {
  document.querySelectorAll('.nav-link').forEach((btn) => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  document.getElementById('themeToggle')?.addEventListener('click', toggleTheme);

  const searchInput = document.getElementById('globalSearch');
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      clearTimeout(searchDebounceTimer);
      searchDebounceTimer = setTimeout(() => triggerGlobalSearch(), 260);
    });
    searchInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        clearTimeout(searchDebounceTimer);
        triggerGlobalSearch();
      }
    });
  }

  const lightbox = document.getElementById('lightbox');
  lightbox?.addEventListener('click', closeLightbox);
  document.getElementById('lightboxImg')?.addEventListener('click', (e) => e.stopPropagation());

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeLightbox();
      return;
    }
    if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return;
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;

    if (state.tab === 'assets' && state.assetItems.length) {
      e.preventDefault();
      const idx = state.assetItems.findIndex((x) => x.asset_id === state.selectedAssetId);
      const nextIdx =
        e.key === 'ArrowDown'
          ? Math.min(state.assetItems.length - 1, idx + 1)
          : Math.max(0, idx - 1);
      const nextId = state.assetItems[nextIdx].asset_id;
      if (nextId !== state.selectedAssetId) {
        selectAsset(nextId);
        const el = document.querySelector(`#assetList .list-item[data-id="${CSS.escape(nextId)}"]`);
        if (el) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      }
    } else if (state.tab === 'raw' && state.rawItems.length) {
      e.preventDefault();
      const idx = state.rawItems.findIndex((x) => x.raw_id === state.selectedRawId);
      const nextIdx =
        e.key === 'ArrowDown'
          ? Math.min(state.rawItems.length - 1, idx + 1)
          : Math.max(0, idx - 1);
      const nextId = state.rawItems[nextIdx].raw_id;
      if (nextId !== state.selectedRawId) {
        selectRaw(nextId);
        const el = document.querySelector(`#rawList .list-item[data-id="${CSS.escape(nextId)}"]`);
        if (el) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      }
    }
  });

  // Re-render KaTeX once deferred katex scripts finish loading
  window.addEventListener('load', () => {
    const art = document.getElementById('academicArticle');
    if (art) renderAllMath(art);
  });
}

function setupHostCommands() {
  bindHostMessageListener({
    onNavigate: async (payload) => {
      const view = String(payload.view || '').toLowerCase();
      if (view === 'factors' || view === 'factor') {
        switchTab('assets');
        setAssetCategory('factor', false);
        await loadAssets(0, false, payload.asset_id || null);
      } else if (view === 'methodologies' || view === 'methodology') {
        switchTab('assets');
        setAssetCategory('methodology', false);
        await loadAssets(0, false, payload.asset_id || null);
      } else if (VALID_TABS.includes(view)) {
        switchTab(view);
        if (view === 'assets' && payload.asset_id) {
          await selectAsset(payload.asset_id);
        }
      } else if (payload.asset_id) {
        switchTab('assets');
        await selectAsset(payload.asset_id);
      }
    },
    onSetFilter: (payload) => {
      switchTab('assets');
      applyExternalFilter(payload);
    },
    onSetTheme: (payload) => {
      if (payload.theme === 'dark' || payload.theme === 'light') {
        setTheme(payload.theme);
      }
    },
  });
}

async function bootstrap() {
  const embedCfg = parseEmbedConfig();
  applyEmbedClasses(embedCfg);

  // Theme precedence: URL ?theme= > localStorage > light
  let savedTheme = null;
  try {
    savedTheme = localStorage.getItem('rhub_theme');
  } catch {
    // Ignore
  }
  setTheme(embedCfg.theme || (savedTheme === 'dark' ? 'dark' : 'light'));

  initAssetsView({
    onJumpToRaw: jumpToRawDocument,
    onOpenLightbox: openLightbox,
    onSyncHash: syncUrlHash,
  });
  initRawView();
  initChartsView({ onJumpDomain: jumpToDomain });
  bindGlobalEvents();
  setupHostCommands();

  const hashRoute = parseHashRoute();
  const startTab = embedCfg.rawView ? embedCfg.initialTab : hashRoute?.tab || 'assets';
  const startCategory = embedCfg.initialCategory || hashRoute?.category || 'factor';
  const startAssetId = embedCfg.assetId || hashRoute?.assetId || null;

  if (startCategory === 'methodology' || startCategory === 'factor') {
    setAssetCategory(startCategory, false);
  }

  switchTab(startTab, { silentHash: true });
  if (startTab === 'assets') {
    await loadAssets(0, false, startAssetId);
  }

  emitToHost('rhub:ready', {
    view: state.tab,
    category: state.assetCategory,
    theme: document.documentElement.getAttribute('data-theme'),
    apiBase: embedCfg.apiBase,
    embed: embedCfg.embed,
  });
}

bootstrap();
