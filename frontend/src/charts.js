/**
 * Native Responsive Interactive SVG Chart Engine (Zero External CDN)
 * Supports: 10Y Treasury Futures 5m, CN/US 10Y Yield Curve, Policy Tone Pulse,
 * and 12-Month Raw Ingestion Trend with hover crosshair & tooltip.
 */

import { esc } from './state.js';

export function bindSvgHover(container, pts, viewW, padL, plotW, getInfo) {
  const svg = container.querySelector('svg');
  if (!svg || !pts.length) return;
  const hit = svg.querySelector('.hit-area');
  const xhair = svg.querySelector('.xhair');
  const xdot = svg.querySelector('.xdot');
  const tip = container.querySelector('.chart-tooltip');
  if (!hit || !xhair || !xdot || !tip) return;

  hit.addEventListener('mousemove', (e) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((e.clientX - rect.left) / rect.width) * viewW;
    const frac = Math.max(0, Math.min(1, (relX - padL) / plotW));
    const idx = Math.round(frac * (pts.length - 1));
    const info = getInfo(idx);
    xhair.setAttribute('x1', info.x.toFixed(1));
    xhair.setAttribute('x2', info.x.toFixed(1));
    xhair.setAttribute('opacity', '1');
    xdot.setAttribute('cx', info.x.toFixed(1));
    xdot.setAttribute('cy', info.y.toFixed(1));
    xdot.setAttribute('opacity', '1');

    tip.innerHTML = info.html;
    tip.classList.add('visible');
    const pxX = (info.x / viewW) * rect.width;
    const tipW = tip.offsetWidth || 160;
    const left = pxX + 16 + tipW > rect.width ? Math.max(8, pxX - tipW - 14) : pxX + 14;
    tip.style.left = `${left}px`;
    tip.style.top = '12px';
  });

  hit.addEventListener('mouseleave', () => {
    xhair.setAttribute('opacity', '0');
    xdot.setAttribute('opacity', '0');
    tip.classList.remove('visible');
  });
}

export function drawFuturesSvg(container, pts) {
  const W = 1040;
  const H = 310;
  const pad = { l: 58, r: 22, t: 18, b: 36 };
  const plotW = W - pad.l - pad.r;
  const priceH = 195;
  const volTop = pad.t + priceH + 14;
  const volH = H - volTop - pad.b;

  const vals = pts.map((p) => p.c);
  let minV = Math.min(...vals);
  let maxV = Math.max(...vals);
  const span = maxV - minV || 1;
  minV -= span * 0.08;
  maxV += span * 0.08;
  const maxVol = Math.max(...pts.map((p) => p.v || 0), 1);

  const xOf = (i) => pad.l + (pts.length === 1 ? plotW / 2 : (i / (pts.length - 1)) * plotW);
  const yOf = (v) => pad.t + ((maxV - v) / (maxV - minV)) * priceH;

  const linePath = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${xOf(i).toFixed(1)},${yOf(p.c).toFixed(1)}`).join(' ');
  const areaPath = `${linePath} L${xOf(pts.length - 1).toFixed(1)},${(pad.t + priceH).toFixed(1)} L${xOf(0).toFixed(1)},${(pad.t + priceH).toFixed(1)} Z`;

  let gridHtml = '';
  for (let g = 0; g <= 4; g += 1) {
    const y = pad.t + (priceH * g) / 4;
    const val = maxV - ((maxV - minV) * g) / 4;
    gridHtml += `<line x1="${pad.l}" y1="${y.toFixed(1)}" x2="${W - pad.r}" y2="${y.toFixed(1)}" stroke="var(--chart-grid)" stroke-width="1"/>`;
    gridHtml += `<text x="${pad.l - 10}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="var(--faint)" font-family="Times New Roman, serif" font-size="11.5">${val.toFixed(2)}</text>`;
  }

  const barW = Math.max(1.5, Math.min(8, (plotW / pts.length) * 0.65));
  const volBars = pts
    .map((p, i) => {
      const h = ((p.v || 0) / maxVol) * volH;
      return `<rect x="${(xOf(i) - barW / 2).toFixed(1)}" y="${(volTop + volH - h).toFixed(1)}" width="${barW.toFixed(1)}" height="${h.toFixed(1)}" fill="var(--line-strong)" rx="1"/>`;
    })
    .join('');

  const tickIdx = [0, Math.floor(pts.length / 3), Math.floor((pts.length * 2) / 3), pts.length - 1];
  const xLabels = [...new Set(tickIdx)]
    .map(
      (i) =>
        `<text x="${xOf(i).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="var(--faint)" font-family="Times New Roman, serif" font-size="11.5">${esc(String(pts[i].t || '').slice(5))}</text>`
    )
    .join('');

  container.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}">
      <defs>
        <linearGradient id="futGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.16"/>
          <stop offset="100%" stop-color="var(--accent)" stop-opacity="0.0"/>
        </linearGradient>
      </defs>
      ${gridHtml}
      <path d="${areaPath}" fill="url(#futGrad)"/>
      <path d="${linePath}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round"/>
      ${volBars}
      ${xLabels}
      <line class="xhair" x1="0" y1="${pad.t}" x2="0" y2="${volTop + volH}" stroke="var(--faint)" stroke-dasharray="3 3" stroke-width="1" opacity="0"/>
      <circle class="xdot" cx="0" cy="0" r="4.5" fill="var(--paper)" stroke="var(--accent)" stroke-width="2.2" opacity="0"/>
      <rect class="hit-area" x="${pad.l}" y="${pad.t}" width="${plotW}" height="${volTop + volH - pad.t}" fill="transparent"/>
    </svg>
    <div class="chart-tooltip"></div>
  `;

  bindSvgHover(container, pts, W, pad.l, plotW, (i) => ({
    x: xOf(i),
    y: yOf(pts[i].c),
    html: `<strong>${esc(pts[i].t)}</strong><br/>收盘 <b>${pts[i].c.toFixed(3)}</b> · 开 ${pts[i].o.toFixed(3)}<br/>高 ${pts[i].h.toFixed(3)} · 低 ${pts[i].l.toFixed(3)}<br/>成交量 ${Math.round(pts[i].v || 0).toLocaleString()} 手`,
  }));
}

export function drawCnUsYieldSvg(container, pts) {
  const W = 1040;
  const H = 310;
  const pad = { l: 54, r: 22, t: 22, b: 36 };
  const plotW = W - pad.l - pad.r;
  const plotH = H - pad.t - pad.b;

  const allVals = pts.flatMap((p) => [p.cn10y, p.us10y]);
  let minV = Math.min(...allVals);
  let maxV = Math.max(...allVals);
  const span = maxV - minV || 1;
  minV -= span * 0.1;
  maxV += span * 0.1;

  const xOf = (i) => pad.l + (pts.length === 1 ? plotW / 2 : (i / (pts.length - 1)) * plotW);
  const yOf = (v) => pad.t + ((maxV - v) / (maxV - minV)) * plotH;

  const cnPath = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${xOf(i).toFixed(1)},${yOf(p.cn10y).toFixed(1)}`).join(' ');
  const usPath = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${xOf(i).toFixed(1)},${yOf(p.us10y).toFixed(1)}`).join(' ');
  const spreadPoly =
    pts.map((p, i) => `${xOf(i).toFixed(1)},${yOf(p.us10y).toFixed(1)}`).join(' ') +
    ' ' +
    [...pts]
      .reverse()
      .map((p, ri) => `${xOf(pts.length - 1 - ri).toFixed(1)},${yOf(p.cn10y).toFixed(1)}`)
      .join(' ');

  let gridHtml = '';
  for (let g = 0; g <= 4; g += 1) {
    const y = pad.t + (plotH * g) / 4;
    const val = maxV - ((maxV - minV) * g) / 4;
    gridHtml += `<line x1="${pad.l}" y1="${y.toFixed(1)}" x2="${W - pad.r}" y2="${y.toFixed(1)}" stroke="var(--chart-grid)" stroke-width="1"/>`;
    gridHtml += `<text x="${pad.l - 10}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="var(--faint)" font-family="Times New Roman, serif" font-size="11.5">${val.toFixed(2)}%</text>`;
  }

  const tickIdx = [0, Math.floor(pts.length / 3), Math.floor((pts.length * 2) / 3), pts.length - 1];
  const xLabels = [...new Set(tickIdx)]
    .map(
      (i) =>
        `<text x="${xOf(i).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="var(--faint)" font-family="Times New Roman, serif" font-size="11.5">${esc(pts[i].t)}</text>`
    )
    .join('');

  container.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}">
      ${gridHtml}
      <polygon points="${spreadPoly}" fill="var(--accent)" opacity="0.06"/>
      <path d="${usPath}" fill="none" stroke="var(--chart-line-2)" stroke-width="1.8" stroke-dasharray="4 3"/>
      <path d="${cnPath}" fill="none" stroke="var(--accent)" stroke-width="2.2"/>
      <g transform="translate(${pad.l + 8}, ${pad.t - 6})">
        <line x1="0" y1="0" x2="16" y2="0" stroke="var(--accent)" stroke-width="2.2"/><text x="22" y="4" fill="var(--ink-2)" font-size="11.5">中国 10Y</text>
        <line x1="90" y1="0" x2="106" y2="0" stroke="var(--chart-line-2)" stroke-width="1.8" stroke-dasharray="4 3"/><text x="112" y="4" fill="var(--muted)" font-size="11.5">美国 10Y</text>
      </g>
      ${xLabels}
      <line class="xhair" x1="0" y1="${pad.t}" x2="0" y2="${pad.t + plotH}" stroke="var(--faint)" stroke-dasharray="3 3" stroke-width="1" opacity="0"/>
      <circle class="xdot" cx="0" cy="0" r="4.5" fill="var(--paper)" stroke="var(--accent)" stroke-width="2.2" opacity="0"/>
      <rect class="hit-area" x="${pad.l}" y="${pad.t}" width="${plotW}" height="${plotH}" fill="transparent"/>
    </svg>
    <div class="chart-tooltip"></div>
  `;

  bindSvgHover(container, pts, W, pad.l, plotW, (i) => {
    const p = pts[i];
    const bp = ((p.cn10y - p.us10y) * 100).toFixed(1);
    return {
      x: xOf(i),
      y: yOf(p.cn10y),
      html: `<strong>${esc(p.t)}</strong><br/>中国 10Y：<b>${p.cn10y.toFixed(3)}%</b><br/>美国 10Y：<b>${p.us10y.toFixed(3)}%</b><br/>中美利差：${Number(bp) > 0 ? '+' : ''}${bp} bp`,
    };
  });
}

export function drawPolicyToneSvg(container, pts) {
  const W = 1040;
  const H = 310;
  const pad = { l: 54, r: 22, t: 20, b: 36 };
  const plotW = W - pad.l - pad.r;
  const plotH = H - pad.t - pad.b;

  const vals = pts.map((p) => p.value);
  let minV = Math.min(...vals, 0);
  let maxV = Math.max(...vals, 0);
  const span = maxV - minV || 1;
  minV -= span * 0.12;
  maxV += span * 0.12;

  const xOf = (i) => pad.l + (pts.length === 1 ? plotW / 2 : (i / (pts.length - 1)) * plotW);
  const yOf = (v) => pad.t + ((maxV - v) / (maxV - minV)) * plotH;
  const zeroY = yOf(0);

  const linePath = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${xOf(i).toFixed(1)},${yOf(p.value).toFixed(1)}`).join(' ');
  const areaPath = `${linePath} L${xOf(pts.length - 1).toFixed(1)},${zeroY.toFixed(1)} L${xOf(0).toFixed(1)},${zeroY.toFixed(1)} Z`;

  let gridHtml = '';
  for (let g = 0; g <= 4; g += 1) {
    const y = pad.t + (plotH * g) / 4;
    const val = maxV - ((maxV - minV) * g) / 4;
    gridHtml += `<line x1="${pad.l}" y1="${y.toFixed(1)}" x2="${W - pad.r}" y2="${y.toFixed(1)}" stroke="var(--chart-grid)" stroke-width="1"/>`;
    gridHtml += `<text x="${pad.l - 10}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="var(--faint)" font-family="Times New Roman, serif" font-size="11.5">${val.toFixed(1)}</text>`;
  }

  const tickIdx = [0, Math.floor(pts.length / 3), Math.floor((pts.length * 2) / 3), pts.length - 1];
  const xLabels = [...new Set(tickIdx)]
    .map(
      (i) =>
        `<text x="${xOf(i).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="var(--faint)" font-family="Times New Roman, serif" font-size="11.5">${esc(pts[i].t)}</text>`
    )
    .join('');

  container.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}">
      ${gridHtml}
      <line x1="${pad.l}" y1="${zeroY.toFixed(1)}" x2="${W - pad.r}" y2="${zeroY.toFixed(1)}" stroke="var(--line-strong)" stroke-width="1.2"/>
      <path d="${areaPath}" fill="var(--accent)" opacity="0.1"/>
      <path d="${linePath}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round"/>
      ${xLabels}
      <line class="xhair" x1="0" y1="${pad.t}" x2="0" y2="${pad.t + plotH}" stroke="var(--faint)" stroke-dasharray="3 3" stroke-width="1" opacity="0"/>
      <circle class="xdot" cx="0" cy="0" r="4.5" fill="var(--paper)" stroke="var(--accent)" stroke-width="2.2" opacity="0"/>
      <rect class="hit-area" x="${pad.l}" y="${pad.t}" width="${plotW}" height="${plotH}" fill="transparent"/>
    </svg>
    <div class="chart-tooltip"></div>
  `;

  bindSvgHover(container, pts, W, pad.l, plotW, (i) => ({
    x: xOf(i),
    y: yOf(pts[i].value),
    html: `<strong>${esc(pts[i].t)}</strong><br/>政策语调均值：<b>${pts[i].value.toFixed(2)}</b><br/>当月政策样本：${pts[i].count} 篇`,
  }));
}

export function drawMonthlyIngestionSvg(container, mPts) {
  if (!mPts || !mPts.length) {
    container.innerHTML = '<div class="empty-state" style="padding:36px">暂无月度积累数据</div>';
    return;
  }
  const W = 540;
  const H = 220;
  const pad = { l: 44, r: 16, t: 16, b: 30 };
  const plotW = W - pad.l - pad.r;
  const plotH = H - pad.t - pad.b;
  const maxV = Math.max(...mPts.map((p) => p.total), 1) * 1.12;
  const xOf = (i) => pad.l + (mPts.length === 1 ? plotW / 2 : (i / (mPts.length - 1)) * plotW);
  const yOf = (v) => pad.t + ((maxV - v) / maxV) * plotH;
  const linePath = mPts.map((p, i) => `${i === 0 ? 'M' : 'L'}${xOf(i).toFixed(1)},${yOf(p.total).toFixed(1)}`).join(' ');
  const areaPath = `${linePath} L${xOf(mPts.length - 1).toFixed(1)},${(pad.t + plotH).toFixed(1)} L${xOf(0).toFixed(1)},${(pad.t + plotH).toFixed(1)} Z`;

  let grid = '';
  for (let g = 0; g <= 3; g += 1) {
    const y = pad.t + (plotH * g) / 3;
    const val = Math.round(maxV * (1 - g / 3));
    grid += `<line x1="${pad.l}" y1="${y.toFixed(1)}" x2="${W - pad.r}" y2="${y.toFixed(1)}" stroke="var(--chart-grid)"/>`;
    grid += `<text x="${pad.l - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="var(--faint)" font-family="Times New Roman, serif" font-size="11">${val}</text>`;
  }

  const xLabs = mPts
    .filter((_, i) => i === 0 || i === mPts.length - 1 || i % 3 === 0)
    .map((p) => {
      const idx = mPts.indexOf(p);
      return `<text x="${xOf(idx).toFixed(1)}" y="${H - 8}" text-anchor="middle" fill="var(--faint)" font-family="Times New Roman, serif" font-size="11">${esc(String(p.month || '').slice(2))}</text>`;
    })
    .join('');

  container.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}">
      <defs>
        <linearGradient id="ingGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.18"/>
          <stop offset="100%" stop-color="var(--accent)" stop-opacity="0"/>
        </linearGradient>
      </defs>
      ${grid}
      <path d="${areaPath}" fill="url(#ingGrad)"/>
      <path d="${linePath}" fill="none" stroke="var(--accent)" stroke-width="2"/>
      ${xLabs}
      <line class="xhair" x1="0" y1="${pad.t}" x2="0" y2="${pad.t + plotH}" stroke="var(--faint)" stroke-dasharray="3 3" opacity="0"/>
      <circle class="xdot" cx="0" cy="0" r="4" fill="var(--paper)" stroke="var(--accent)" stroke-width="2" opacity="0"/>
      <rect class="hit-area" x="${pad.l}" y="${pad.t}" width="${plotW}" height="${plotH}" fill="transparent"/>
    </svg>
    <div class="chart-tooltip"></div>
  `;

  bindSvgHover(container, mPts, W, pad.l, plotW, (i) => {
    const p = mPts[i];
    return {
      x: xOf(i),
      y: yOf(p.total),
      html: `<strong>${esc(p.month)}</strong><br/>总计 <b>${p.total}</b> 篇<br/>政策 ${p.policy || 0} · 公众号 ${p.wechat || 0} · 研报 ${p.report || 0} · 快讯 ${p.news || 0}`,
    };
  });
}
