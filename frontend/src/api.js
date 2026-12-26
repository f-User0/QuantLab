/**
 * Unified REST Client for Research Hub API (/api/v1/...)
 * Supports same-origin hosting as well as decoupled static hosting via ?apiBase= or window.RHUB_API_BASE.
 */

export function resolveApiBase() {
  try {
    const params = new URLSearchParams(window.location.search);
    const fromQuery = params.get('apiBase');
    if (fromQuery !== null && fromQuery.trim() !== '') {
      return fromQuery.trim().replace(/\/+$/, '');
    }
  } catch {
    // Ignore URL parsing errors in non-standard hosts
  }
  if (typeof window !== 'undefined' && typeof window.RHUB_API_BASE === 'string' && window.RHUB_API_BASE.trim()) {
    return window.RHUB_API_BASE.trim().replace(/\/+$/, '');
  }
  return '';
}

export const API_BASE = resolveApiBase();

export function apiUrl(path) {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE}${normalized}`;
}

async function requestJson(path, options = {}) {
  const res = await fetch(apiUrl(path), {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = `请求失败 (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody && (errBody.detail || errBody.message)) {
        detail = String(errBody.detail || errBody.message);
      }
    } catch {
      // Non-JSON error body
    }
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

function buildQuery(params = {}) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      sp.set(k, String(v));
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : '';
}

/* =========================================================================
 * Assets (/api/v1/assets)
 * ========================================================================= */
export function fetchAssets(params = {}) {
  return requestJson(`/api/v1/assets${buildQuery(params)}`);
}

export function fetchAssetDetail(assetId) {
  return requestJson(`/api/v1/assets/${encodeURIComponent(assetId)}`);
}

export function patchAsset(assetId, payload) {
  return requestJson(`/api/v1/assets/${encodeURIComponent(assetId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function batchActionAssets(payload) {
  return requestJson('/api/v1/assets/batch-action', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function exportAssetUrl(assetId) {
  return apiUrl(`/api/v1/assets/${encodeURIComponent(assetId)}/export`);
}

export async function exportBatchAssets(assetIds) {
  const res = await fetch(apiUrl('/api/v1/assets/export-batch'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ asset_ids: assetIds }),
  });
  if (!res.ok) {
    throw new Error(`批量导出失败 (${res.status})`);
  }
  return res.json();
}

/* =========================================================================
 * Raw Documents (/api/v1/raw)
 * ========================================================================= */
export function fetchRawList(params = {}) {
  return requestJson(`/api/v1/raw${buildQuery(params)}`);
}

export function fetchRawDetail(rawId) {
  return requestJson(`/api/v1/raw/${encodeURIComponent(rawId)}`);
}

export async function fetchRawPreview(rawId) {
  try {
    return await requestJson(`/api/v1/raw/${encodeURIComponent(rawId)}/preview`);
  } catch (err) {
    if (err && err.status === 404) {
      return null;
    }
    throw err;
  }
}

export function rawFileUrl(rawId, page = null) {
  const base = apiUrl(`/api/v1/raw/${encodeURIComponent(rawId)}/file`);
  return page ? `${base}#page=${encodeURIComponent(page)}` : base;
}

export function rawSystemAction(rawId, action) {
  return requestJson(`/api/v1/raw/${encodeURIComponent(rawId)}/${encodeURIComponent(action)}`, {
    method: 'POST',
  });
}

/* =========================================================================
 * Charts, Sources, Quarantine, Catalog & Prompts
 * ========================================================================= */
export function fetchMarketCurves() {
  return requestJson('/api/v1/charts/market-curves');
}

export function fetchChartsOverview() {
  return requestJson('/api/v1/charts/overview');
}

export function fetchSourcesMatrix() {
  return requestJson('/api/v1/sources/matrix');
}

export function fetchQuarantine(limit = 50) {
  return requestJson(`/api/v1/quarantine${buildQuery({ limit })}`);
}

export function resolveQuarantine(qid, resolvedStatus = 'discarded') {
  return requestJson(`/api/v1/quarantine/${encodeURIComponent(qid)}/resolve`, {
    method: 'POST',
    body: JSON.stringify({ resolved_status: resolvedStatus }),
  });
}

export function rebuildCatalog() {
  return requestJson('/api/v1/catalog/rebuild', { method: 'POST' });
}

export function fetchPrompts() {
  return requestJson('/api/v1/prompts');
}

export function fetchSchema() {
  return requestJson('/api/v1/schema');
}

export function curatedFileUrl(relPath) {
  const clean = String(relPath || '').replace(/^\/+/, '');
  return apiUrl(`/api/v1/curated/file/${encodeURI(clean)}`);
}
