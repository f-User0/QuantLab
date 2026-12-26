/**
 * View 5: API 文档 (Calm Warm-Paper Schema, Discovery URLs & Integration Guide)
 * Reads live from GET /api/v1/schema.
 */

import { API_BASE, fetchSchema } from '../api.js';
import { esc, showToast, state } from '../state.js';

export async function loadApiDocsTab(force = false) {
  if (state.apiSchemaLoaded && !force) return;
  const container = document.getElementById('apiDocsCanvas');
  if (!container) return;

  container.innerHTML = '<div class="empty-state">正在加载 API 与数据库结构文档…</div>';

  try {
    const data = await fetchSchema();
    state.apiSchemaData = data;
    state.apiSchemaLoaded = true;
    renderApiDocs(container, data);
  } catch (err) {
    container.innerHTML = `<div class="error-state">${esc(err.message || '加载 API 文档失败（请确认后端已启动并支持 /api/v1/schema）')}</div>`;
  }
}

function resolveFullUrl(baseUrl, pathOrUrl) {
  if (!pathOrUrl) return '';
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
  const origin = (baseUrl || API_BASE || window.location.origin).replace(/\/+$/, '');
  const p = pathOrUrl.startsWith('/') ? pathOrUrl : `/${pathOrUrl}`;
  return `${origin}${p}`;
}

async function copyText(text, label = '已复制到剪贴板') {
  try {
    await navigator.clipboard.writeText(text);
    showToast(label);
  } catch {
    showToast('复制失败，请手动选中复制');
  }
}

function renderDiscoveryCard(service) {
  const baseUrl = service.base_url || API_BASE || window.location.origin;
  const urls = service.discovery_urls || {};
  const entries = [
    {
      key: 'llms_txt',
      label: 'AI Agent 接入入口',
      badge: '推荐给 Agent',
      path: urls.llms_txt || '/llms.txt',
      desc: '精简纯文本发现清单，适合直接粘贴给其他 AI Agent / Claude / Cursor 自动接入',
    },
    {
      key: 'markdown_docs',
      label: 'Markdown 完整文档',
      path: urls.markdown_docs || '/api-docs.md',
      desc: '人类与脚本皆可读的完整接口与表结构说明文档',
    },
    {
      key: 'json_schema',
      label: '实时 JSON Schema',
      path: urls.json_schema || '/api/v1/schema',
      desc: '本页面实时读取的机器可读结构清单（含表字段、行数、筛选枚举与示例）',
    },
    {
      key: 'swagger_ui',
      label: 'Swagger 交互调试',
      path: urls.swagger_ui || '/docs',
      desc: 'FastAPI 在线接口调试面板，支持浏览器内直接发请求测试',
    },
    {
      key: 'openapi_json',
      label: 'OpenAPI 3.1 规范',
      path: urls.openapi_json || '/openapi.json',
      desc: '标准 OpenAPI JSON，可直接导入 Postman / Insomnia / MCP 工具生成客户端',
    },
  ];

  return `
    <section class="prompt-card">
      <div class="prompt-card-head">
        <div>
          <h2 class="prompt-card-title">一键接入地址</h2>
          <div class="prompt-card-meta">给其他 Agent、回测脚本或工作台只需提供一个本地服务地址即可自动发现全部表与接口</div>
        </div>
      </div>
      <div class="discovery-list">
        ${entries
          .map((item) => {
            const fullUrl = resolveFullUrl(baseUrl, item.path);
            return `
              <div class="discovery-row">
                <div class="discovery-main">
                  <div class="discovery-title-line">
                    <span class="discovery-label">${esc(item.label)}</span>
                    ${item.badge ? `<span class="api-mini-badge">${esc(item.badge)}</span>` : ''}
                  </div>
                  <div class="discovery-desc">${esc(item.desc)}</div>
                  <a class="discovery-url" href="${esc(fullUrl)}" target="_blank" rel="noopener">${esc(fullUrl)}</a>
                </div>
                <button class="subtle-btn copy-btn" type="button" data-copy="${esc(fullUrl)}" data-label="已复制 ${esc(item.label)} 地址">复制地址</button>
              </div>
            `;
          })
          .join('')}
      </div>
    </section>
  `;
}

function renderDatabaseCard(database, liveSummary) {
  const tables = database.tables || [];
  const fc = (liveSummary && liveSummary.formula_coverage) || null;
  const summaryParts = [];
  if (liveSummary && liveSummary.factor_count !== undefined) {
    summaryParts.push(`具体因子 ${liveSummary.factor_count} 条`);
  }
  if (liveSummary && liveSummary.methodology_count !== undefined) {
    summaryParts.push(`方法论 ${liveSummary.methodology_count} 条`);
  }
  if (fc && fc.factor_total) {
    summaryParts.push(`因子公式覆盖 ${fc.factor_with_latex}/${fc.factor_total}`);
  }

  return `
    <section class="prompt-card">
      <div class="prompt-card-head">
        <div>
          <h2 class="prompt-card-title">统一数据库表结构</h2>
          <div class="prompt-card-meta">
            ${esc(database.db_file || 'SQLite 统一研究库')}
            ${summaryParts.length ? ` · ${esc(summaryParts.join(' · '))}` : ''}
          </div>
        </div>
      </div>

      ${
        tables.length
          ? tables
              .map((tbl, idx) => {
                const cols = tbl.columns || [];
                const layerText = tbl.layer ? `${tbl.layer} · ` : '';
                return `
                  <details class="appendix-fold api-table-fold" ${idx === 0 ? 'open' : ''}>
                    <summary>
                      <span class="api-table-summary-left">
                        <code class="api-code-inline">${esc(tbl.name)}</code>
                        <span class="api-table-desc">${esc(layerText)}${esc(tbl.description || '')}</span>
                      </span>
                      <span class="api-row-count">${Number(tbl.row_count || 0).toLocaleString()} 行</span>
                    </summary>
                    <div class="fold-content">
                      ${
                        cols.length
                          ? `<table class="three-line" style="margin:0;font-size:13.5px">
                              <thead><tr><th>字段名</th><th>类型</th><th>说明</th></tr></thead>
                              <tbody>
                                ${cols
                                  .map(
                                    (c) => `
                                  <tr>
                                    <td style="font-family:var(--font-mono);font-size:12.5px;color:var(--ink)">${esc(c.name)}${
                                      tbl.primary_key === c.name ? ' <span class="api-pk-tag">PK</span>' : ''
                                    }</td>
                                    <td style="font-family:var(--font-mono);font-size:12px;color:var(--muted)">${esc(c.type || 'TEXT')}</td>
                                    <td>${esc(c.description || '—')}</td>
                                  </tr>
                                `
                                  )
                                  .join('')}
                              </tbody>
                            </table>`
                          : '<p style="font-size:13px;color:var(--faint);margin:0">暂无字段明细。</p>'
                      }
                    </div>
                  </details>
                `;
              })
              .join('')
          : '<p style="font-size:13.5px;color:var(--muted);margin:0">暂无表结构信息。</p>'
      }
    </section>
  `;
}

function renderEndpointsAndEnumsCard(endpoints, enums, baseUrl) {
  const enumEntries = [
    { key: 'category', title: '分类 (category)' },
    { key: 'asset_class', title: '资产范围 (asset_class)' },
    { key: 'freq', title: '频率范围 (freq)' },
    { key: 'verification_status', title: '验证状态 (verification_status)' },
  ].filter((e) => enums && enums[e.key]);

  const enumHtml = enumEntries.length
    ? `
      <div class="api-enums-grid">
        ${enumEntries
          .map((e) => {
            const val = enums[e.key];
            const items = Array.isArray(val)
              ? val.map((x) => (typeof x === 'object' ? `${x.value || x.code}（${x.label || x.name || ''}）` : String(x)))
              : Object.entries(val).map(([k, v]) => `${k}（${v}）`);
            return `
              <div class="prompt-rule-box">
                <div class="prompt-rule-title">${esc(e.title)}</div>
                <div class="api-enum-tags">
                  ${items.map((txt) => `<span class="api-enum-chip">${esc(txt)}</span>`).join('')}
                </div>
              </div>
            `;
          })
          .join('')}
      </div>
    `
    : '';

  const epRows = (endpoints || [])
    .map((ep) => {
      const method = String(ep.method || 'GET').toUpperCase();
      const params = Array.isArray(ep.parameters)
        ? ep.parameters.map((p) => (typeof p === 'object' ? p.name : String(p))).join(', ')
        : typeof ep.parameters === 'object' && ep.parameters
          ? Object.keys(ep.parameters).join(', ')
          : '';
      const exUrl = ep.example_url ? resolveFullUrl(baseUrl, ep.example_url) : '';
      return `
        <tr>
          <td><span class="http-method http-${esc(method.toLowerCase())}">${esc(method)}</span></td>
          <td style="font-family:var(--font-mono);font-size:12.5px;color:var(--ink)">${esc(ep.path)}</td>
          <td>${esc(ep.summary || '—')}${params ? `<div style="font-size:12px;color:var(--faint);font-family:var(--font-mono);margin-top:2px">参数：${esc(params)}</div>` : ''}</td>
          <td style="white-space:nowrap">
            ${
              exUrl
                ? `<button class="text-btn copy-btn" type="button" data-copy="${esc(exUrl)}" data-label="已复制示例请求 URL">复制示例</button>`
                : '—'
            }
          </td>
        </tr>
      `;
    })
    .join('');

  return `
    <section class="prompt-card">
      <div class="prompt-card-head">
        <div>
          <h2 class="prompt-card-title">核心 REST 接口与筛选枚举</h2>
          <div class="prompt-card-meta">所有接口均统一前缀 <code class="api-code-inline">/api/v1</code>，返回标准 UTF-8 JSON</div>
        </div>
      </div>

      ${enumHtml}

      ${
        epRows
          ? `<div style="overflow-x:auto;margin-top:16px">
              <table class="three-line" style="margin:0;font-size:13.5px">
                <thead><tr><th>方法</th><th>路径</th><th>用途与查询参数</th><th></th></tr></thead>
                <tbody>${epRows}</tbody>
              </table>
            </div>`
          : ''
      }
    </section>
  `;
}

function renderQuickstartCard(quickstart) {
  const blocks = [
    { key: 'curl', title: 'cURL 快速查询', code: quickstart.curl },
    { key: 'python_requests', title: 'Python (requests)', code: quickstart.python_requests },
    { key: 'python_sdk', title: 'Python (urllib / 零依赖)', code: quickstart.python_sdk },
    { key: 'iframe_embed', title: 'iframe 灵活嵌入示例', code: quickstart.iframe_embed },
  ].filter((b) => b.code);

  if (!blocks.length) return '';

  return `
    <section class="prompt-card">
      <div class="prompt-card-head">
        <div>
          <h2 class="prompt-card-title">快速调用示例</h2>
          <div class="prompt-card-meta">开箱即用的命令行、Python 脚本与前端嵌入代码片段</div>
        </div>
      </div>

      ${blocks
        .map(
          (b) => `
        <div class="quickstart-block">
          <div class="quickstart-head">
            <span class="quickstart-title">${esc(b.title)}</span>
            <button class="subtle-btn copy-btn" type="button" data-copy="${esc(b.code)}" data-label="已复制 ${esc(b.title)} 代码">复制代码</button>
          </div>
          <pre class="prompt-code-box" style="margin-top:8px">${esc(b.code)}</pre>
        </div>
      `
        )
        .join('')}
    </section>
  `;
}

function renderApiDocs(container, data) {
  const service = data.service || {};
  const database = data.database || {};
  const enums = data.enums || {};
  const liveSummary = data.live_summary || {};
  const endpoints = data.endpoints || [];
  const quickstart = data.quickstart || {};
  const baseUrl = service.base_url || API_BASE || window.location.origin;

  const dbBadge = database.engine || 'SQLite WAL + FTS5';

  container.innerHTML = `
    <header class="prompts-header">
      <div>
        <h1 class="prompts-title">API 与数据库文档</h1>
        <p class="prompts-sub">${esc(service.description || '前后端分离统一数据契约、本地发现地址与 SQLite 表结构实时自省')}</p>
      </div>
      <span class="prompt-version-tag">${esc(dbBadge)}</span>
    </header>
    ${renderDiscoveryCard(service)}
    ${renderDatabaseCard(database, liveSummary)}
    ${renderEndpointsAndEnumsCard(endpoints, enums, baseUrl)}
    ${renderQuickstartCard(quickstart)}
  `;

  container.querySelectorAll('.copy-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const text = btn.dataset.copy || '';
      const label = btn.dataset.label || '已复制';
      if (text) copyText(text, label);
    });
  });
}
