/** 네이버 원본 창 하나를 그린다. */

import { effectiveMain, householdFact, shown } from '../dock';
import type { Dock } from '../dock';
import { mainsInItemOrder } from '../fill/items';
import { button, el } from '../lib/dom';
import { buildGroupAmount, sumRows } from './amounts';
import { buildDepositCard, buildInfo } from './info';
import { buildHouseholdChip, buildRow } from './row';
import { mounts, syncStatus } from './status';
import { buildWidthHint, widthHintFor } from './width';

interface Group {
  /** 본품의 번호. 본품을 정하지 못한 묶음은 null 이다. */
  key: string | null;
  label: string;
}

/** 주문번호가 둘 이상이면 모두 적고, '워크벤치에서 열기'가 여는 것에 표시를 단다. */
function buildOrderNos(dock: Dock): HTMLElement {
  const label = el('span', 'naver-dock-orderno', '주문번호 ');
  dock.orderNos.forEach((orderNo, index) => {
    if (index) label.appendChild(document.createTextNode(' · '));
    const opensHere = dock.orderNos.length > 1 && dock.workbenchUrl && orderNo === dock.workbenchOrderNo;
    const one = el('span', opensHere ? 'naver-dock-orderno-open' : '', orderNo);
    if (opensHere) one.title = '워크벤치에서 열기가 여는 주문';
    label.appendChild(one);
  });
  return label;
}

function buildWorkbenchLink(url: string): HTMLElement {
  const link = el('a', 'naver-dock-wb', '워크벤치에서 열기 ↗') as HTMLAnchorElement;
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener';
  return link;
}

/** 본품이 둘 이상이면 어느 것을 넣을지 사람이 정해야 하므로 누르지 못하게 한다. */
function buildFillAll(mainCount: number): HTMLElement {
  const fillAll = button('btn btn-sm btn-outline-primary naver-dock-fillall', '⤵ 전부 넣기');
  fillAll.setAttribute('data-naver-dock-fill-all', '1');
  fillAll.disabled = mainCount > 1;
  fillAll.title = mainCount > 1
    ? `본품이 ${mainCount}개입니다 — 칩을 하나씩 누르세요`
    : '제품명·색상·손잡이·W(가로·총폭) 를 한 번에 넣습니다';
  return fillAll;
}

function buildHead(dock: Dock, withClose: boolean): HTMLElement {
  const head = el('div', 'naver-dock-hd');
  head.appendChild(el('b', 'naver-dock-title', '🏪 네이버 원본'));
  if (dock.orderNos.length) head.appendChild(buildOrderNos(dock));
  if (dock.workbenchUrl) head.appendChild(buildWorkbenchLink(dock.workbenchUrl));
  head.appendChild(buildFillAll(dock.mains.length));
  head.appendChild(el('span', 'naver-dock-prog'));
  if (withClose) {
    const close = button('btn btn-sm btn-outline-secondary', '닫기');
    close.setAttribute('data-naver-dock-close', '1');
    head.appendChild(close);
  }
  return head;
}

function groupsOf(dock: Dock): Group[] {
  const mains = mainsInItemOrder(document, dock.mains).map((main, index) => ({
    key: main.external_id,
    label: (dock.mains.length > 1 ? `본품 ${index + 1} — ` : '본품 — ') + main.label,
  }));
  return [...mains, { key: dock.assignCommon, label: '공통(주문 전체)' }, { key: null, label: '귀속 미정 — 사람이 지정' }];
}

/** 합계와 총폭은 지금 이 묶음에 그리는 줄로 센다. 사람이 본품을 바꾸면 머리말과 줄이 함께 바뀐다. */
function buildGroup(dock: Dock, group: Group): Node {
  const nodes = document.createDocumentFragment();
  const rows = dock.rows.filter((row) => (row.role === 'main' ? row.external_id : effectiveMain(row)) === group.key);
  if (!rows.length) return nodes;
  const mainRow = dock.rows.find((row) => row.role === 'main' && row.external_id === group.key);
  const groupNo = mainRow ? mainRow.external_order_no : null;
  const header = el('div', 'naver-dock-grp', group.label);
  const house = mainRow ? buildHouseholdChip(dock, groupNo) : null;
  if (house) header.appendChild(house);
  const sum = buildGroupAmount(sumRows(rows), mainRow);
  if (sum) header.appendChild(sum);
  nodes.appendChild(header);
  const note = mainRow ? householdFact(dock, groupNo)?.note : '';
  if (note) nodes.appendChild(el('div', 'naver-dock-hh-note', `⚠ ${note}`));
  const width = widthHintFor(dock, group.key, rows, mainRow);
  if (width) nodes.appendChild(buildWidthHint(width));
  for (const row of rows) nodes.appendChild(buildRow(dock, row, groupNo));
  return nodes;
}

function buildFoot(): HTMLElement {
  const foot = el('div', 'naver-dock-ft');
  const done = button('btn btn-success btn-sm', '확인 완료');
  done.setAttribute('data-naver-dock-done', '1');
  foot.appendChild(done);
  foot.appendChild(el('span', 'naver-dock-hint'));
  return foot;
}

function buildPanel(dock: Dock, withClose: boolean): DocumentFragment {
  const panel = document.createDocumentFragment();
  panel.appendChild(buildHead(dock, withClose));
  for (const part of [buildInfo(dock), buildDepositCard(dock)]) if (part) panel.appendChild(part);
  const progress = el('div', 'naver-dock-pbar');
  progress.appendChild(document.createElement('i'));
  panel.appendChild(progress);
  const list = el('div', 'naver-dock-bd');
  for (const group of groupsOf(dock)) list.appendChild(buildGroup(dock, group));
  panel.appendChild(list);
  panel.appendChild(buildFoot());
  return panel;
}

/** 옆에 붙은 창과 서랍을 모두 새로 그린다. */
export function render(): void {
  if (!shown.dock) return;
  for (const mount of mounts()) {
    mount.textContent = '';
    mount.appendChild(buildPanel(shown.dock, mount.getAttribute('data-naver-dock-mount') === 'drawer'));
  }
  syncStatus();
}
