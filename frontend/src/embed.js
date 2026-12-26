/**
 * Flexible Embed Adapter (iframe / Micro-Frontend / Obsidian / Notion / Workbench)
 *
 * Supported URL Query Parameters:
 *   ?embed=1                 Enable compact embed layout (100% parent width/height)
 *   ?hideNav=1               Hide top navigation bar
 *   ?view=factors|methodologies|assets|raw|charts|prompts|api
 *   ?asset_id=...            Pre-select a specific factor/methodology on boot
 *   ?theme=light|dark        Force initial color theme
 *   ?apiBase=http://...      Connect to a decoupled backend API origin
 *
 * Outbound postMessage Events (to window.parent):
 *   { source: 'research-hub', type: 'rhub:ready', payload: { view, category, theme, apiBase, embed } }
 *   { source: 'research-hub', type: 'rhub:selectAsset', payload: { asset_id, title, asset_category, verification_status } }
 *   { source: 'research-hub', type: 'rhub:batchDone', payload: { action, count, asset_ids } }
 *   { source: 'research-hub', type: 'rhub:navigateDone', payload: { view, category } }
 *
 * Inbound postMessage Commands (from host page):
 *   { type: 'rhub:navigate', payload: { view, asset_id, category } }
 *   { type: 'rhub:setFilter', payload: { q, category, asset_class, freq, verification_status, domain } }
 *   { type: 'rhub:setTheme', payload: { theme: 'light' | 'dark' } }
 */

import { API_BASE } from './api.js';

function parseBoolParam(val) {
  if (val === null || val === undefined) return false;
  const s = String(val).trim().toLowerCase();
  return s === '1' || s === 'true' || s === 'yes';
}

export function parseEmbedConfig() {
  const params = new URLSearchParams(window.location.search);
  const embed = parseBoolParam(params.get('embed'));
  const hideNav = parseBoolParam(params.get('hideNav'));
  const rawView = (params.get('view') || '').trim().toLowerCase();
  const assetId = (params.get('asset_id') || '').trim() || null;
  const rawTheme = (params.get('theme') || '').trim().toLowerCase();
  const theme = rawTheme === 'dark' || rawTheme === 'light' ? rawTheme : null;

  let initialTab = 'assets';
  let initialCategory = null;

  if (rawView === 'factors' || rawView === 'factor') {
    initialTab = 'assets';
    initialCategory = 'factor';
  } else if (rawView === 'methodologies' || rawView === 'methodology') {
    initialTab = 'assets';
    initialCategory = 'methodology';
  } else if (rawView === 'assets') {
    initialTab = 'assets';
  } else if (rawView === 'raw' || rawView === 'charts' || rawView === 'prompts' || rawView === 'api') {
    initialTab = rawView;
  }

  return {
    embed,
    hideNav,
    rawView,
    initialTab,
    initialCategory,
    assetId,
    theme,
    apiBase: API_BASE,
  };
}

export function applyEmbedClasses(cfg) {
  const root = document.documentElement;
  if (cfg.embed) root.classList.add('is-embed');
  if (cfg.hideNav) root.classList.add('hide-nav');
}

export function emitToHost(type, payload = {}) {
  try {
    if (window.parent && window.parent !== window) {
      window.parent.postMessage(
        {
          source: 'research-hub',
          type,
          payload,
          timestamp: Date.now(),
        },
        '*'
      );
    }
  } catch {
    // Ignore cross-origin postMessage restrictions
  }
}

export function bindHostMessageListener(handlers = {}) {
  window.addEventListener('message', (event) => {
    const data = event && event.data;
    if (!data || typeof data !== 'object' || typeof data.type !== 'string') return;
    if (!data.type.startsWith('rhub:')) return;

    const payload = data.payload && typeof data.payload === 'object' ? data.payload : data;

    if (data.type === 'rhub:navigate' && typeof handlers.onNavigate === 'function') {
      handlers.onNavigate(payload);
    } else if (data.type === 'rhub:setFilter' && typeof handlers.onSetFilter === 'function') {
      handlers.onSetFilter(payload);
    } else if (data.type === 'rhub:setTheme' && typeof handlers.onSetTheme === 'function') {
      handlers.onSetTheme(payload);
    }
  });
}
