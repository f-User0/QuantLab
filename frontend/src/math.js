/**
 * Offline KaTeX Math Renderer (Hardened v10.1)
 * - Sanitizes multi-line LLM LaTeX (\n -> \begin{aligned}...\end{aligned})
 * - Strict KaTeX rendering with graceful clean Unicode/italic fallback:
 *   guarantees ZERO `.katex-error` nodes across the entire page.
 * - Renders unwrapped LaTeX inline tokens inside Chinese prose, construction steps,
 *   and symbol explanation tables (e.g. \hat x_{t|t-1}, \sigma_{imp}, \Delta P_t,
 *   \tanh\left(...\right), \operatorname{...}, \mathrm{...}, \mathbb{...}, \mathbf{...}).
 */

const GREEK_UNICODE = {
  alpha: 'α',
  beta: 'β',
  gamma: 'γ',
  delta: 'δ',
  epsilon: 'ε',
  varepsilon: 'ε',
  zeta: 'ζ',
  eta: 'η',
  theta: 'θ',
  iota: 'ι',
  kappa: 'κ',
  lambda: 'λ',
  mu: 'μ',
  nu: 'ν',
  xi: 'ξ',
  pi: 'π',
  rho: 'ρ',
  sigma: 'σ',
  tau: 'τ',
  upsilon: 'υ',
  phi: 'φ',
  varphi: 'φ',
  chi: 'χ',
  psi: 'ψ',
  omega: 'ω',
  Gamma: 'Γ',
  Delta: 'Δ',
  Theta: 'Θ',
  Lambda: 'Λ',
  Xi: 'Ξ',
  Pi: 'Π',
  Sigma: 'Σ',
  Phi: 'Φ',
  Psi: 'Ψ',
  Omega: 'Ω',
  times: '×',
  cdot: '·',
  pm: '±',
  leq: '≤',
  le: '≤',
  geq: '≥',
  ge: '≥',
  neq: '≠',
  approx: '≈',
  infty: '∞',
  sum: '∑',
  prod: '∏',
  partial: '∂',
  nabla: '∇',
};

export function sanitizeDisplayTex(rawTex) {
  let tex = String(rawTex || '').trim().replace(/^\$\$|\$\$$/g, '').trim();
  if (!tex) return '';
  tex = tex.replace(/\\n/g, '\n');
  const lines = tex
    .split(/\r?\n/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (lines.length > 1 && !/\\begin\{/.test(tex)) {
    return `\\begin{aligned} ${lines.join(' \\\\ ')} \\end{aligned}`;
  }
  return tex;
}

/**
 * Normalizes common shorthand LLM LaTeX before handing to strict KaTeX:
 * - `\hat x` -> `\hat{x}`, `\tilde \sigma` -> `\tilde{\sigma}`, etc.
 */
function normalizeInlineTex(raw) {
  let tex = String(raw || '').trim();
  if (!tex) return '';
  // Normalize accent commands with unbraced single arg: \hat x -> \hat{x}, \bar \sigma -> \bar{\sigma}
  tex = tex.replace(
    /\\(hat|widehat|tilde|widetilde|bar|overline|vec|dot|ddot|check|breve)\s+(\\[a-zA-Z]+|[A-Za-z0-9])/g,
    '\\$1{$2}'
  );
  // Balance unmatched \left / \right if an excerpt was clipped
  const leftCount = (tex.match(/\\left(?![a-zA-Z])/g) || []).length;
  const rightCount = (tex.match(/\\right(?![a-zA-Z])/g) || []).length;
  if (leftCount !== rightCount) {
    tex = tex.replace(/\\left(?![a-zA-Z])/g, '').replace(/\\right(?![a-zA-Z])/g, '');
  }
  return tex;
}

/**
 * Graceful clean Unicode/italic fallback when a malformed LaTeX snippet fails strict KaTeX.
 */
function formatReadableFallback(rawTex) {
  let s = String(rawTex || '').trim();
  s = s.replace(/\\(text|mathrm|mathbf|mathbb|operatorname|mathit)\{([^{}]*)\}/g, '$2');
  s = s.replace(/\\(hat|widehat)\{([^{}]*)\}/g, '$2̂');
  s = s.replace(/\\(bar|overline)\{([^{}]*)\}/g, '$2̄');
  s = s.replace(/\\(tilde|widetilde)\{([^{}]*)\}/g, '$2̃');
  s = s.replace(/\\([a-zA-Z]+)/g, (_, cmd) => GREEK_UNICODE[cmd] || cmd);
  s = s.replace(/[{}]/g, '');
  return s;
}

function renderKatexStrictOrFallback(rawTex, targetEl, displayMode = false) {
  const normalized = normalizeInlineTex(rawTex);
  if (!normalized) return false;

  if (typeof window.katex !== 'undefined') {
    try {
      window.katex.render(normalized, targetEl, {
        displayMode,
        throwOnError: true,
        strict: false,
      });
      return true;
    } catch {
      // Fall through to clean readable fallback — NEVER emit .katex-error
    }
  }

  targetEl.textContent = formatReadableFallback(normalized);
  if (!displayMode) {
    targetEl.classList.add('math-inline-fallback');
  }
  return false;
}

/**
 * Renders unwrapped LaTeX commands/subscripts embedded directly inside Chinese prose,
 * construction steps, or indicator_explanations table cells.
 */
function renderUnwrappedLatexInNode(rootEl) {
  if (typeof window.katex === 'undefined' || !rootEl) return;

  const SKIP_TAGS = new Set(['SCRIPT', 'NOSCRIPT', 'STYLE', 'TEXTAREA', 'PRE', 'CODE', 'OPTION', 'SVG']);

  // Comprehensive pattern for unwrapped inline LaTeX tokens:
  // 1) Accent commands with unbraced or braced arg + optional sub/superscripts: \hat x_{t|t-1}, \bar r_t
  // 2) Operator/font commands with braced arg + optional sub/superscripts: \operatorname{...}, \mathrm{...}, \mathbb{...}, \mathbf{...}
  // 3) \Delta / \nabla followed by variable + optional sub/superscripts: \Delta P_t, \Delta P_{t}
  // 4) General LaTeX commands with args/subscripts/superscripts/parens: \sigma_{imp}, \tanh\left(...\right), \frac{a}{b}
  // 5) Algebraic variable with braced subscript/superscript: R_{t}, X_{i,t}, P_{t|t-1}
  const SUB_SUP = '(?:[_^](?:\\{[^{}]+\\}|[A-Za-z0-9|+-]+))';
  const ARG_PART = `(?:\\s*(?:${SUB_SUP}|\\{[^{}]*\\}|\\([^()]*\\)|\\\\left\\([\\s\\S]*?\\\\right\\)|\\\\left\\[[\\s\\S]*?\\\\right\\]))`;
  const LATEX_FRAG_RE = new RegExp(
    [
      // 1) Accents: \hat x_{t|t-1}, \hat{x}_{t|t-1}, \tilde \sigma_t
      `\\\\(?:hat|widehat|tilde|widetilde|bar|overline|vec|dot|ddot)(?:\\s+(?:\\\\[a-zA-Z]+|[A-Za-z0-9])|\\{[^{}]+\\})${SUB_SUP}*`,
      // 2) \Delta P_t, \Delta P_{t}, \nabla f(x)
      `\\\\(?:Delta|nabla)\\s+[A-Za-z](?:[A-Za-z0-9]*)${SUB_SUP}*`,
      // 3) \operatorname{...}, \mathrm{...}, \mathbb{...}, \mathbf{...}
      `\\\\(?:operatorname|mathrm|mathbb|mathbf|mathcal|text)\\{[^{}]+\\}${SUB_SUP}*`,
      // 4) General command with arguments / sub-superscripts: \sigma_{imp}, \tanh\left(...\right), \frac{a}{b}
      `\\\\[a-zA-Z]+${ARG_PART}+`,
      // 5) Bare known LaTeX symbol command (e.g. \sigma, \alpha, \beta, \infty)
      `\\\\(?:alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|kappa|lambda|mu|nu|xi|pi|rho|sigma|tau|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Phi|Psi|Omega|infty|pm|times|cdot|leq|geq|neq|approx)(?![a-zA-Z])`,
      // 6) Plain variable with braced sub/superscript: R_{t}, X_{i,t}
      `\\b[A-Za-z][A-Za-z0-9]*(?:[_^]\\{[^{}]+\\})+`,
    ].join('|'),
    'g'
  );

  const walker = document.createTreeWalker(rootEl, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      if (!node.nodeValue || (!node.nodeValue.includes('\\') && !/[_^]\{/.test(node.nodeValue))) {
        return NodeFilter.FILTER_REJECT;
      }
      let p = node.parentNode;
      while (p && p !== rootEl) {
        if (
          SKIP_TAGS.has(p.nodeName) ||
          (p.classList &&
            (p.classList.contains('katex') ||
              p.classList.contains('katex-display') ||
              p.classList.contains('math-inline-fallback'))) ||
          (p.hasAttribute && (p.hasAttribute('data-katex-display') || p.hasAttribute('data-katex-inline')))
        ) {
          return NodeFilter.FILTER_REJECT;
        }
        p = p.parentNode;
      }
      return NodeFilter.FILTER_ACCEPT;
    },
  });

  const textNodes = [];
  let cur;
  while ((cur = walker.nextNode())) {
    textNodes.push(cur);
  }

  textNodes.forEach((node) => {
    const text = node.nodeValue;
    LATEX_FRAG_RE.lastIndex = 0;
    let lastIdx = 0;
    let match;
    let replaced = false;
    const frag = document.createDocumentFragment();

    while ((match = LATEX_FRAG_RE.exec(text)) !== null) {
      const token = match[0];
      if (!token.includes('\\') && !/[_^]\{/.test(token)) continue;
      if (match.index > lastIdx) {
        frag.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
      }
      const span = document.createElement('span');
      renderKatexStrictOrFallback(token, span, false);
      frag.appendChild(span);
      replaced = true;
      lastIdx = match.index + token.length;
    }

    if (replaced) {
      if (lastIdx < text.length) {
        frag.appendChild(document.createTextNode(text.slice(lastIdx)));
      }
      node.parentNode?.replaceChild(frag, node);
    }
  });
}

/**
 * Safety sweep: guarantees strictly ZERO `.katex-error` elements remain anywhere in rootEl.
 */
function purgeAnyKatexErrors(rootEl) {
  if (!rootEl) return;
  rootEl.querySelectorAll('.katex-error').forEach((errEl) => {
    const raw = errEl.textContent || '';
    const span = document.createElement('span');
    span.className = 'math-inline-fallback';
    span.textContent = formatReadableFallback(raw);
    errEl.replaceWith(span);
  });
}

export function renderAllMath(rootEl) {
  if (!rootEl) return;

  if (typeof window.katex !== 'undefined') {
    rootEl.querySelectorAll('[data-katex-display]').forEach((el) => {
      const tex = sanitizeDisplayTex(el.getAttribute('data-katex-display'));
      if (!tex) return;
      renderKatexStrictOrFallback(tex, el, true);
    });

    rootEl.querySelectorAll('[data-katex-inline]').forEach((el) => {
      const tex = String(el.getAttribute('data-katex-inline') || '')
        .trim()
        .replace(/^\$|\$$/g, '')
        .trim();
      if (!tex) return;
      renderKatexStrictOrFallback(tex, el, false);
    });
  }

  if (typeof window.renderMathInElement === 'function') {
    try {
      window.renderMathInElement(rootEl, {
        delimiters: [
          { left: '$$', right: '$$', display: true },
          { left: '$', right: '$', display: false },
          { left: '\\[', right: '\\]', display: true },
          { left: '\\(', right: '\\)', display: false },
        ],
        throwOnError: true,
        strict: false,
        errorCallback: () => {},
        ignoredTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code', 'option'],
      });
    } catch {
      // Graceful fallback handled below
    }
  }

  // Pass for unwrapped inline LaTeX tokens inside prose, steps & symbol tables
  renderUnwrappedLatexInNode(rootEl);

  // Final guarantee: zero .katex-error nodes anywhere
  purgeAnyKatexErrors(rootEl);
}
