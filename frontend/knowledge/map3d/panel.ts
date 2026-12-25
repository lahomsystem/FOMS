/** 뇌 보기 옆 패널 — 그림과 같은 내용을 글로 보여 주고, 목록 단추(data-brain3d-pick)로도 고르게 한다. */
import type { Neighbour } from '../item/types';
import type { Display } from '../lib/types';
import { clear, el, typeChip } from '../shell/dom';
import { itemHref, linkInfo, stateClasses } from '../shell/view';
import * as core from './core';
import type { BrainAround as Around } from './types';

export interface PanelPlace {
  card: HTMLElement;
  display: Display;
  panel: HTMLElement;
  startKey: string;
}

function panelHead(tab: PanelPlace, data: Around): void {
  const base = tab.card.getAttribute('data-item-base')!;
  const head = el('div', { cls: 'brain3d-panel__head' });
  head.appendChild(typeChip(tab.display, data.start.type));
  head.appendChild(el('a', { cls: 'brain3d-panel__name', text: data.start.name,
                             attrs: { href: itemHref(base, data.start.key) } }));
  tab.panel.appendChild(head);
  const code = core.regionOf(data.start.type, data.start.layer);
  const region = core.REGIONS.find(function (r) { return r.code === code; });
  if (region) tab.panel.appendChild(el('p', { cls: 'brain3d-panel__region', text: '위치: ' + region.name + ', ' + region.layer }));
  if (data.start.key !== tab.startKey) {
    tab.panel.appendChild(el('button', { cls: 'brain-btn', text: '처음 지식으로 돌아가기',
                                         attrs: { type: 'button', 'data-brain3d-pick': tab.startKey } }));
  }
}

function panelRow(tab: PanelPlace, it: Neighbour): HTMLElement {
  const row = el('li', { cls: ['brain-item', 'brain-type--' + it.type].concat(stateClasses(it)).join(' ') });
  row.appendChild(el('button', { cls: 'brain3d-panel__pick', text: it.name,
                                 attrs: { type: 'button', 'data-brain3d-pick': it.key, title: '그림에서 선택' } }));
  row.appendChild(el('span', { cls: 'brain3d-panel__via', text: it.via.map(function (k) {
    return linkInfo(tab.display, k).label;
  }).join(', ') }));
  row.appendChild(el('a', { cls: 'brain-btn', text: '열기',
                            attrs: { href: itemHref(tab.card.getAttribute('data-item-base')!, it.key) } }));
  return row;
}

/** 고른 항목 · 부위 · 연결된 지식 목록. */
export function renderPanel(tab: PanelPlace, data: Around): void {
  clear(tab.panel);
  panelHead(tab, data);
  const direct = data.items.filter(function (it) { return it.depth === 1; });
  tab.panel.appendChild(el('h3', { cls: 'brain3d-panel__title', text: '연결된 지식 ' + direct.length + '개' +
                                   (data.truncated ? ' (앞의 ' + data.items.length + '개만 표시)' : '') }));
  const list = el('ul', { cls: 'brain3d-panel__list' });
  direct.forEach(function (it) { list.appendChild(panelRow(tab, it)); });
  if (!direct.length) list.appendChild(el('li', { cls: 'brain-empty', text: '연결 없음' }));
  tab.panel.appendChild(list);
}
