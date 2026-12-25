/**
 * 찾기 · 지식 목록의 표 줄 그리기. 미리 보기도 같은 작은 부품을 쓴다. 글은 textContent 로만.
 *
 * 줄을 누르거나 Enter 면 미리 보기가 열린다(듣개는 main.ts).
 */

import type { Display, Names } from '../lib/types';
import { el } from '../shell/dom';
import { itemHref } from '../shell/view';
import type { Group, Row } from './types';
import { num, pageQuery, rowModel, type RowModel } from './view';

/** 줄을 그릴 때 필요한 것. */
export interface RowContext {
  display: Display;
  icons: Names;
  itemBase: string;
}

const COLUMNS = 9;

/** 아이콘(장식) — Blueprint 이름 + 더할 class. */
export function icon(name: string, extra?: string): HTMLSpanElement {
  return el('span', { cls: 'f-i i-' + name + (extra ? ' ' + extra : ''), attrs: { 'aria-hidden': 'true' } });
}

/** 꼬리표. */
export function tag(text: string, cls?: string): HTMLSpanElement {
  return el('span', { cls: 'f-tag' + (cls ? ' ' + cls : ''), text: text });
}

/** 아이콘 + 글 한 덩어리(f-type — 작은 회색 글). */
export function typeMark(name: string, text: string): HTMLSpanElement {
  const node = el('span', { cls: 'f-type' });
  node.appendChild(icon(name));
  node.appendChild(document.createTextNode(text));
  return node;
}

function cell(child: string | Node, cls?: string): HTMLTableCellElement {
  const td = el('td', { cls: cls || undefined });
  if (typeof child === 'string') td.textContent = child;
  else if (child) td.appendChild(child);
  return td;
}

/** 이름 칸 — 상세로 가는 링크와 그 아래 유형 · 꼬리표. */
function nameCell(ctx: RowContext, m: RowModel): HTMLTableCellElement {
  const name = el('td', { cls: 'fb-row__name' });
  name.appendChild(el('a', { cls: 'f-strong', text: m.name, attrs: { href: itemHref(ctx.itemBase, m.key) } }));
  const under = el('span', { cls: 'f-row f-gap4 fb-row__under' });  // 꼬리표가 많으면 다음 줄로(칸을 넓히지 않는다)
  under.appendChild(typeMark(m.icon, m.typeLabel));
  m.flags.forEach(function (f) { under.appendChild(tag(f.text, f.cls + ' fb-flag')); });
  name.appendChild(under);
  return name;
}

/** 지식 줄 하나 — ctx: {display, icons, itemBase}. */
export function itemRow(ctx: RowContext, item: Row): HTMLTableRowElement {
  const m = rowModel(item, ctx.display, ctx.icons);
  const tr = el('tr', { cls: 'fb-row', attrs: { 'data-ds-row-key': m.key, tabindex: '0' } });
  const name = nameCell(ctx, m);
  tr.appendChild(name);
  tr.appendChild(cell(m.team, 'f-td-nw fb-td-wrap'));
  tr.appendChild(cell(m.brand, 'f-td-nw'));
  tr.appendChild(cell(tag(m.status, m.statusCls), 'f-td-nw'));
  const conf = el('span', { cls: 'f-row-nw f-gap4 fb-conf' });
  conf.appendChild(icon(m.confIcon, m.confCls));
  conf.appendChild(document.createTextNode(m.conf));
  tr.appendChild(cell(conf, 'f-td-nw fb-td-wrap'));
  tr.appendChild(cell(m.gradeCls ? tag(m.grade, m.gradeCls) : m.grade, 'f-td-nw'));
  tr.appendChild(cell(m.used, 'f-td-num'));
  tr.appendChild(cell(m.checked, 'f-td-nw f-num'));
  tr.appendChild(cell(m.due.warn ? tag(m.due.text, 'f-tag-minimal f-tag-warning') : m.due.text, 'f-td-nw f-num'));
  return tr;
}

/** 유형 묶음 머리 줄(찾기) — 앞 몇 개만 왔으면 '표에서 모두 보기'. */
export function groupRow(ctx: RowContext & { pageUrl: string }, group: Group): HTMLTableRowElement {
  const tr = el('tr', { cls: 'fb-group-row' });
  const th = el('th', { attrs: { colspan: String(COLUMNS), scope: 'colgroup' } });
  const head = el('span', { cls: 'f-row-nw' });
  const info = (ctx.display.types || {})[group.type];
  const title = el('span', { cls: 'f-row-nw f-gap4 f-strong' });
  title.appendChild(icon((ctx.icons || {})[group.type] || 'circle', 'f-i-muted'));
  title.appendChild(document.createTextNode(info ? info.label : group.type));
  head.appendChild(title);
  head.appendChild(el('span', { cls: 'f-count', text: num(group.count) }));
  if (group.count > (group.items || []).length) {
    head.appendChild(el('a', { cls: 'f-btn f-btn-minimal f-btn-small f-push', text: '목록에서 모두 보기',
                                   attrs: { href: ctx.pageUrl + pageQuery('table', group.type),
                                            'data-ds-type': group.type } }));
  }
  th.appendChild(head);
  tr.appendChild(th);
  return tr;
}

/** 빈 줄 하나(글만). */
export function noteRow(text: string): HTMLTableRowElement {
  const tr = el('tr', { cls: 'fb-note-row' });
  tr.appendChild(el('td', { cls: 'f-muted', text: text, attrs: { colspan: String(COLUMNS) } }));
  return tr;
}
