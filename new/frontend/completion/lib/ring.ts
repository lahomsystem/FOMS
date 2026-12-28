/** 폰 맨 위 '이번 주' 고리. */
import { html, type Html } from '../../shell/html';

const CIRCUMFERENCE = 251.3;

interface RingPart {
  count: number;
  color: string;
  label: string;
  dotClass?: string;
}

interface Ring {
  total: number;
  done: number;
  parts: RingPart[];
  centerLabel: string;
  range: string;
  headline: string;
}

function oneDecimal(n: number): number {
  return Math.round(n * 10) / 10;
}

/** 조각을 앞 조각이 끝난 자리에서 이어 그린다. */
function arcs(parts: readonly RingPart[], total: number): Html[] {
  let offset = 0;
  return parts.filter((part) => total && part.count).map((part) => {
    const length = oneDecimal((part.count / total) * CIRCUMFERENCE);
    const start = offset ? html` stroke-dashoffset="-${offset}"` : '';
    offset = oneDecimal(offset + length);
    return html`<circle cx="46" cy="46" r="40" fill="none" stroke="${part.color}" stroke-width="10"
      stroke-dasharray="${length} ${CIRCUMFERENCE}"${start}/>`;
  });
}

function legendItem({ dotClass, label, count }: RingPart): Html {
  return html`<li><span class="foms-cmp-dot9${dotClass && ` ${dotClass}`}"></span>${label} <b>${count}</b></li>`;
}

export function ringHtml(ring: Ring): Html {
  const total = Math.max(ring.total, 0);
  return html`
    <div class="foms-cmp-ring__chart">
      <svg width="92" height="92" viewBox="0 0 92 92" aria-hidden="true">
        <circle cx="46" cy="46" r="40" fill="none" stroke="#ffffff" stroke-width="10"/>
        ${arcs(ring.parts, total)}
      </svg>
      <div class="foms-cmp-ring__center">
        <span class="foms-cmp-ring__big">${ring.done}/${total}</span>
        <span class="foms-cmp-ring__small">${ring.centerLabel}</span>
      </div>
    </div>
    <div class="foms-cmp-ring__text">
      <div class="foms-cmp-ring__range">이번 주 · ${ring.range}</div>
      <div class="foms-cmp-ring__headline">${ring.headline}</div>
      <ul class="foms-cmp-legend">${ring.parts.map(legendItem)}</ul>
    </div>`;
}
