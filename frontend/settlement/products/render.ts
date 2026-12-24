/** 받아 둔 모델로 카드를 모두 다시 그린다. */

import { find, findAll, setHidden } from '../lib/dom';
import { renderChannels } from './channels';
import { SEGMENT_KEYS } from './controls';
import { renderFamilies } from './families';
import { rich } from './format';
import type { RichPart } from './format';
import type { Frame } from './frame';
import { renderKpis } from './kpi';
import { renderUnmapped } from './quality';
import { renderSeries } from './series';
import { renderTrend } from './trend';

/** 단추의 눌림 표시를 지금 고른 것에 맞춘다. */
function syncControls({ root, view }: Frame): void {
  for (const key of SEGMENT_KEYS) {
    const attribute = `data-products-${key}`;
    for (const button of findAll(root, `[${attribute}]`)) {
      button.setAttribute('aria-pressed', String(button.getAttribute(attribute) === view.choices[key]));
    }
  }
  find(root, '[data-products-trscale]')?.setAttribute('aria-pressed', String(view.freeScale));
}

function renderRange({ root, model }: Frame): void {
  const node = find(root, '[data-products-range]');
  if (!node) return;
  node.replaceChildren();
  const range = model.data.range ?? {};
  const from = range.date_from || '';
  const to = range.date_to || '';
  const parts: RichPart[] = ['조회 기간 ', { b: from === to ? from : `${from} ~ ${to}` }, ' · 시공일 기준'];
  if (from && from <= model.today && model.today <= to) {
    parts.push(' · ', { cls: 's-pr-partial', t: `오늘(${model.today})이 든 기간 — 실제 매출은 오늘까지 완료된 주문만` });
  }
  rich(node, parts);
}

export function renderAll(frame: Frame): void {
  const { root, model } = frame;
  syncControls(frame);
  setHidden(find(root, '[data-products-empty]'), model.total.expected > 0 || model.total.actual > 0);
  renderRange(frame);
  renderKpis(frame);
  renderFamilies(frame);
  renderChannels(frame);
  renderSeries(frame);
  renderTrend(frame);
  renderUnmapped(frame);
}
