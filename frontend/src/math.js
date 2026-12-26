/**
 * Offline KaTeX Math Renderer
 * - Sanitizes multi-line LLM LaTeX (\n -> \begin{aligned}...\end{aligned})
 * - Auto-renders $...$ / $$...$$ / \(...\) / \[...\] inside prose
 * - Safely renders unwrapped LaTeX fragments inside Chinese prose/table cells
 *   (e.g. \tanh\left(...\right), \frac{...}{...}, R_{t}, X_{i,t})
 */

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
 * Renders unwrapped LaTeX commands/subscripts (e.g. \tanh\left(...\right), \frac{a}{b}, R_{t})
 * embedded directly inside Chinese prose or indicator_explanations table cells.
 */
function renderUnwrappedLatexInNode(rootEl) {
  if (typeof window.katex === 'undefined' || !rootEl) return;

  const SKIP_TAGS = new Set(['SCRIPT', 'NOSCRIPT', 'STYLE', 'TEXTAREA', 'PRE', 'CODE', 'OPTION', 'SVG']);
  // Matches either:
  // 1) A LaTeX command sequence with balanced args/parens like \tanh\left(...\right) or \frac{...}{...}
  // 2) An algebraic symbol with explicit braced/simple subscript or superscript like R_{t}, \sigma_{i,t}, X^{2}
  const LATEX_FRAG_RE =
    /(?:\\[a-zA-Z]+(?:\s*(?:[_^](?:\{[^{}]*\}|[a-zA-Z0-9])|\{[^{}]*\}|\([^()]*\)|\\left\([\s\S]*?\\right\)|\\left\[[\s\S]*?\\right\]))+|\\[a-zA-Z]+(?:\{[^{}]*\})*|\b[A-Za-z][A-Za-z0-9]*(?:[_^]\{[^{}]+\})+)/g;

  const walker = document.createTreeWalker(rootEl, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      if (!node.nodeValue || (!node.nodeValue.includes('\\') && !/[_^]\{/.test(node.nodeValue))) {
        return NodeFilter.FILTER_REJECT;
      }
      let p = node.parentNode;
      while (p && p !== rootEl) {
        if (
          SKIP_TAGS.has(p.nodeName) ||
          (p.classList && (p.classList.contains('katex') || p.classList.contains('katex-display'))) ||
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
      // Skip plain English words or URLs/paths
      if (!token.includes('\\') && !/[_^]\{/.test(token)) continue;
      if (match.index > lastIdx) {
        frag.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
      }
      const span = document.createElement('span');
      try {
        window.katex.render(token, span, { displayMode: false, throwOnError: false, strict: false });
        frag.appendChild(span);
        replaced = true;
      } catch {
        frag.appendChild(document.createTextNode(token));
      }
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

export function renderAllMath(rootEl) {
  if (!rootEl) return;

  if (typeof window.katex !== 'undefined') {
    rootEl.querySelectorAll('[data-katex-display]').forEach((el) => {
      const tex = sanitizeDisplayTex(el.getAttribute('data-katex-display'));
      if (!tex) return;
      try {
        window.katex.render(tex, el, { displayMode: true, throwOnError: false, strict: false });
      } catch {
        el.textContent = tex;
      }
    });

    rootEl.querySelectorAll('[data-katex-inline]').forEach((el) => {
      const tex = String(el.getAttribute('data-katex-inline') || '')
        .trim()
        .replace(/^\$|\$$/g, '')
        .trim();
      if (!tex) return;
      try {
        window.katex.render(tex, el, { displayMode: false, throwOnError: false, strict: false });
      } catch {
        el.textContent = tex;
      }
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
        throwOnError: false,
        strict: false,
        ignoredTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code', 'option'],
      });
    } catch {
      // Graceful fallback to raw text
    }
  }

  // Fallback pass for unwrapped LaTeX commands inside prose / indicator explanation tables
  renderUnwrappedLatexInNode(rootEl);
}
