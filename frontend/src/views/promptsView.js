/**
 * View 4: Prompt 规范 (Quiet Read-Only Specification & Run History View)
 * Fetches centralized fixed local-LLM prompts from GET /api/v1/prompts.
 */

import { fetchPrompts } from '../api.js';
import { esc, showToast, state } from '../state.js';

export async function loadPromptsTab(force = false) {
  if (state.promptsLoaded && !force) return;
  const container = document.getElementById('promptsCanvas');
  if (!container) return;

  container.innerHTML = '<div class="empty-state">正在加载本地大模型 Prompt 规范…</div>';

  try {
    const data = await fetchPrompts();
    state.promptsData = data;
    state.promptsLoaded = true;
    renderPrompts(container, data);
  } catch (err) {
    container.innerHTML = `<div class="error-state">${esc(err.message || '加载 Prompt 规范失败')}</div>`;
  }
}

function renderRuleList(title, items) {
  if (!Array.isArray(items) || !items.length) return '';
  return `
    <div class="prompt-rule-box">
      <div class="prompt-rule-title">${esc(title)}</div>
      <ul>${items.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
    </div>
  `;
}

const PROMPT_TITLE_MAP = {
  chunk_text_clean: 'L1 · 研报文本与碎片公式精洗（chunk_text_clean）',
  stage_a_split_discover: 'Stage A · 具体因子 / 方法论严格分诊发现（stage_a_split_discover）',
  stage_b_concrete_factor: 'Stage B · 单一具体因子出版级研究笔记合成（stage_b_concrete_factor）',
  stage_b_methodology: 'Stage B · 研究与挖掘方法论出版级笔记合成（stage_b_methodology）',
  formula_formalize: 'L3 · 缺失数学公式形式化与符号补全（formula_formalize）',
};

function formatPromptText(p) {
  const sections = [];
  const sys = typeof p.system_prompt === 'string' ? p.system_prompt.trim() : '';
  const usr =
    typeof p.user_prompt_template === 'string'
      ? p.user_prompt_template.trim()
      : typeof p.template === 'object' && p.template && typeof p.template.user_prompt_template === 'string'
        ? p.template.user_prompt_template.trim()
        : typeof p.template === 'string'
          ? p.template.trim()
          : '';
  if (sys) sections.push(`【System Prompt】\n${sys}`);
  if (usr) sections.push(`【User Prompt Template】\n${usr}`);
  if (!sections.length && typeof p.content === 'string' && p.content.trim()) {
    sections.push(p.content.trim());
  }
  return sections.join('\n\n────────────────────────\n\n');
}

function renderPrompts(container, data) {
  const prompts = data.prompts || [];
  const version =
    data.version ||
    data.spec_version ||
    (prompts[0] && prompts[0].version) ||
    'v6.1';
  const defaultModel = data.default_model || (prompts[0] && prompts[0].default_model) || '';
  const registryFile = data.registry_file || 'configs/prompts/local_llm_prompts.yaml';
  const recentRuns = data.prompt_runs || data.recent_runs || [];

  const promptCardsHtml = prompts.length
    ? prompts
        .map((p, idx) => {
          const key = p.prompt_key || p.key || '';
          const title = PROMPT_TITLE_MAP[key] || p.title || p.name || key || `Prompt 规范 #${idx + 1}`;
          const desc = p.description || p.purpose || p.summary || '';
          const tplObj = typeof p.template === 'object' && p.template ? p.template : {};
          const stage = p.stage || tplObj.stage || '';
          const model = p.default_model || p.model || tplObj.default_model || defaultModel;
          const temp = p.temperature !== undefined && p.temperature !== null ? p.temperature : tplObj.temperature;
          const maxTok = p.max_tokens !== undefined && p.max_tokens !== null ? p.max_tokens : tplObj.max_tokens;
          const metaParts = [
            key ? `标识：${key}` : '',
            p.version ? `版本：${p.version}` : '',
            stage ? `阶段：${stage}` : '',
            model ? `默认模型：${model}` : '',
            temp !== undefined && temp !== null ? `温度：${temp}` : '',
            maxTok !== undefined && maxTok !== null ? `最大输出：${maxTok} tokens` : '',
          ].filter(Boolean);

          const posRules = p.positive_rules || tplObj.positive_examples || [];
          const negRules = p.negative_rules || tplObj.negative_examples || [];
          const extraRules = p.rules || tplObj.hard_constraints || [];

          const rulesHtml =
            posRules.length || negRules.length || extraRules.length
              ? `
                <div class="prompt-rules-grid">
                  ${renderRuleList('正向判定 / 具体因子边界', posRules)}
                  ${renderRuleList('反向判定 / 方法论边界', negRules)}
                  ${renderRuleList('核心硬约束规则', extraRules)}
                </div>
              `
              : '';

          const promptText = formatPromptText(p);

          return `
            <article class="prompt-card">
              <div class="prompt-card-head">
                <div>
                  <h2 class="prompt-card-title">${esc(title)}</h2>
                  ${desc ? `<div class="prompt-card-meta">${esc(desc)}</div>` : ''}
                  ${metaParts.length ? `<div class="prompt-card-meta" style="margin-top:4px;color:var(--faint)">${esc(metaParts.join(' · '))}</div>` : ''}
                </div>
                ${
                  promptText
                    ? `<button class="subtle-btn copy-prompt-btn" type="button" data-idx="${idx}">复制 Prompt</button>`
                    : ''
                }
              </div>
              ${rulesHtml}
              ${promptText ? `<pre class="prompt-code-box">${esc(promptText)}</pre>` : ''}
            </article>
          `;
        })
        .join('')
    : '<div class="empty-state">后端尚未登记固定 Prompt 模板。</div>';

  const runsHtml = recentRuns.length
    ? `
      <section class="prompt-card">
        <div class="prompt-card-head" style="margin-bottom:10px">
          <div>
            <h2 class="prompt-card-title">历史抽取与治理运行记录</h2>
            <div class="prompt-card-meta">记录近期本地大模型按固定规范执行的批量抽取与统一入库留痕</div>
          </div>
        </div>
        <div style="overflow-x:auto">
          <table class="three-line" style="margin:6px 0 0;font-size:14px">
            <thead>
              <tr>
                <th>运行时间</th>
                <th>Prompt / 版本</th>
                <th>模型</th>
                <th class="num">处理篇数</th>
                <th class="num">具体因子</th>
                <th class="num">方法论</th>
                <th class="num">拦截入审</th>
              </tr>
            </thead>
            <tbody>
              ${recentRuns
                .map((r) => {
                  const ts = String(r.started_at || r.created_at || r.run_at || '—').slice(0, 16).replace('T', ' ');
                  const taskName = [r.prompt_key, r.prompt_version].filter(Boolean).join(' · ') || r.run_id || '批量治理';
                  const modelName = r.model_name || r.model || '本地模型';
                  const docs = r.docs_processed ?? r.doc_count ?? '—';
                  const factors = r.factors_created ?? '—';
                  const methods = r.methodologies_created ?? '—';
                  const rejected = r.rejected_count ?? '—';
                  return `
                    <tr>
                      <td style="white-space:nowrap">${esc(ts)}</td>
                      <td>${esc(taskName)}</td>
                      <td>${esc(modelName)}</td>
                      <td class="num">${esc(docs)}</td>
                      <td class="num">${esc(factors)}</td>
                      <td class="num">${esc(methods)}</td>
                      <td class="num">${esc(rejected)}</td>
                    </tr>
                  `;
                })
                .join('')}
            </tbody>
          </table>
        </div>
      </section>
    `
    : '';

  container.innerHTML = `
    <header class="prompts-header">
      <div>
        <h1 class="prompts-title">本地大模型 Prompt 规范</h1>
        <p class="prompts-sub">权威注册表：${esc(registryFile)}${defaultModel ? ` · 默认模型 ${esc(defaultModel)}` : ''}</p>
      </div>
      <span class="prompt-version-tag">版本 ${esc(version)}</span>
    </header>
    ${promptCardsHtml}
    ${runsHtml}
  `;

  container.querySelectorAll('.copy-prompt-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const idx = Number(btn.dataset.idx);
      const item = prompts[idx];
      const text = item ? formatPromptText(item) : '';
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        showToast('已复制完整 Prompt 原文');
      } catch {
        showToast('复制失败，请手动选中复制');
      }
    });
  });
}
