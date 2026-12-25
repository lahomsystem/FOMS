/**
 * 온톨로지 화면의 그리기 조각. 꼬리표 · 표 · 칸 · 탭 · 길 표시 · 왼쪽 목록 · 점검 점수 칸 · 원본 위치 칸.
 *
 * 글자는 모두 textContent 로만 넣는다.
 */

import { clear, el } from '../shell/dom';
import { icon } from '../shell/icon';
import { details } from '../shell/words';
import type { ErpDetail, ErpSource, Pick, Summary } from './types';
import { fails, healthText, matches, score } from './view';
import type { Fail, NavModel, Score } from './view';

export { icon };

/** 꼬리표 — tone '' · primary · success · warning · danger. */
export function tag(text: string, tone?: string, opts?: { solid?: boolean; extra?: string; icon?: string }): HTMLSpanElement {
  const o = opts || {};
  const cls = 'f-tag' + (o.solid ? '' : ' f-tag-minimal') + (tone ? ' f-tag-' + tone : '') + (o.extra ? ' ' + o.extra : '');
  return el('span', { cls: cls, children: [o.icon ? icon(o.icon) : null, document.createTextNode(text)] });
}

export function small(text: string, extra?: string): HTMLSpanElement {
  return el('span', { cls: 'f-small f-muted' + (extra ? ' ' + extra : ''), text: text });
}

/** 코드 글(표 · 칸 · 도구 이름) — 점 · 밑줄 · 빗금 · 쉼표 뒤에서만 줄을 바꿀 수 있게 <wbr> 를 끼운다(글자 단위로 끊지 않는다). */
export function code(text: unknown, extra?: string): HTMLSpanElement {
  const node = el('span', { cls: 'f-mono' + (extra ? ' ' + extra : '') });
  const parts = String(text === null || text === undefined ? '' : text).match(/[^._/,]+[._/,]*|[._/,]+/g) || [];
  parts.forEach(function (part, n) {
    if (n) node.appendChild(document.createElement('wbr'));
    node.appendChild(document.createTextNode(part));
  });
  return node;
}

export function cell(value: unknown, cls?: string): HTMLTableCellElement {
  const empty = value === null || value === undefined || value === '';
  if (value && (value as Node).nodeType) return el('td', { cls: cls || undefined, children: [value as Node] });
  return el('td', { cls: cls || undefined, text: empty ? '—' : String(value) });
}

/** 표가 담긴 칸보다 넓으면 줄마다 카드(.is-stacked — brain-ds-onto.css)로 바꾼다. 화면을 키워 보거나 폰에서 볼 때 옆으로 밀지
 *  않게 하려는 것이다. 칸 폭으로 재므로 @container 를 모르는 옛 브라우저에서도 같다. 숨은 탭(폭 0)은 열릴 때 다시 잰다. */
const fitWidth = typeof WeakMap === 'function' ? new WeakMap<Element, number>() : null;

function fitTable(box: Element, force?: boolean): void {
  const width = box.clientWidth;
  const t = box.firstChild as HTMLElement | null;
  if (!width || !t || (!force && fitWidth && fitWidth.get(box) === width)) return;
  if (fitWidth) fitWidth.set(box, width);
  t.classList.remove('is-stacked');
  if (box.scrollWidth > width + 1) t.classList.add('is-stacked');
}

const fitter: ResizeObserver | null = typeof ResizeObserver === 'function' ? new ResizeObserver(function (entries) {
  entries.forEach(function (entry) {
    if (entry.target.isConnected) fitTable(entry.target); else fitter?.unobserve(entry.target);
  });
}) : null;

function refitAll(force: boolean): void {
  document.querySelectorAll('.fb-onto-table-box').forEach(function (box) { fitTable(box, force); });
}

/** 화면 폭과 글꼴이 바뀌면 표를 다시 잰다. 온톨로지 화면을 켤 때 한 번 부른다. */
export function startKit(): void {
  if (!fitter) window.addEventListener('resize', function () { refitAll(false); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { refitAll(true); });
}

/** 표 — rows 는 <tr> 목록. 칸마다 머리 이름을 data-label 로 달아 카드 모습에서 값 앞에 보인다(첫 칸은 카드 제목이라 없음). */
export function table(headers: string[], rows: HTMLElement[]): HTMLDivElement {
  const head = el('tr', { children: headers.map(function (h) { return el('th', { text: h, attrs: { scope: 'col' } }); }) });
  rows.forEach(function (row) {
    Array.prototype.forEach.call(row.children, function (td, i) {
      if (i && headers[i]) td.setAttribute('data-label', headers[i]);
    });
  });
  const box = el('div', { cls: 'f-section-body-flush f-scroll-x fb-onto-table-box', children: [el('table', {
    cls: 'f-table f-table-compact fb-onto-table', children: [el('thead', { children: [head] }), el('tbody', { children: rows })] })] });
  if (fitter) fitter.observe(box); else window.setTimeout(function () { fitTable(box, true); }, 0);
  return box;
}

/** 칸 — 머리(제목 · 덧붙일 것) + 몸. */
export function section(title: string, extras: Node[] | null, body: Node, more?: Node | null): HTMLElement {
  const head = el('div', { cls: 'f-section-head', children: [el('span', { cls: 'f-section-title', text: title })]
    .concat((extras || []) as HTMLSpanElement[]) });
  return el('section', { cls: 'f-section', children: [head, body, more || null] });
}

export function emptyLine(text: string): HTMLParagraphElement {
  return el('p', { cls: 'f-small f-muted fb-onto-empty', text: text });
}

/** 작은 탭 — panes: [{key, label, nodes}], first = 처음 고를 key. [탭 줄, 몸] 을 돌려준다. */
export function tabs(panes: { key: string; label: string; nodes: (Node | null)[] }[], first: string): [HTMLDivElement, HTMLDivElement] {
  const bar = el('div', { cls: 'f-tabs', attrs: { role: 'tablist', 'aria-label': '상세 정보 탭' } });
  const box = el('div', { cls: 'f-col f-gap16' });
  panes.forEach(function (pane) {
    const on = pane.key === first;
    bar.appendChild(el('button', { cls: 'f-tab', text: pane.label, attrs: {
      type: 'button', role: 'tab', 'aria-selected': on ? 'true' : 'false', 'data-onto-pane': pane.key } }));
    box.appendChild(el('div', { cls: 'f-col f-gap16', attrs: { role: 'tabpanel', 'data-onto-body': pane.key,
                                                                hidden: on ? null : 'hidden' }, children: pane.nodes }));
  });
  bar.addEventListener('click', function (event) {
    const btn = (event.target as Element).closest('[data-onto-pane]');
    if (!btn) return;
    const key = btn.getAttribute('data-onto-pane');
    bar.querySelectorAll('[data-onto-pane]').forEach(function (b) {
      b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
    });
    box.querySelectorAll<HTMLElement>('[data-onto-body]').forEach(function (body) { body.hidden = body.getAttribute('data-onto-body') !== key; });
  });
  return [bar, box];
}

/** 길 표시 — parts: [{text, kind?, id?}](마지막이 지금 · kind 가 있는 앞 줄만 누를 수 있다 — 'home' = 처음 고를 것). */
export function crumbs(parts: { text: string; kind?: string; id?: string }[]): HTMLDivElement {
  const nav = el('div', { cls: 'f-breadcrumbs', attrs: { 'aria-label': '현재 위치' } });
  parts.forEach(function (part, i) {
    if (i) nav.appendChild(icon('chevron-right'));
    if (i === parts.length - 1) nav.appendChild(el('span', { cls: 'f-current', text: part.text }));
    else if (part.kind) nav.appendChild(el('button', { cls: 'fb-onto-crumb', text: part.text, attrs: {
      type: 'button', 'data-onto-kind': part.kind, 'data-onto-id': part.id || 'all' } }));
    else nav.appendChild(el('span', { text: part.text }));
  });
  return nav;
}

/** 상세 머리 — {typeText, typeIcon, title, code, tags: [node]}. */
export function header(h: { typeText: string; typeIcon: string; title: string; tags?: (Node | null)[] }): HTMLDivElement {
  return el('div', { cls: 'f-row', children: [
    el('span', { cls: 'f-type', children: [icon(h.typeIcon), document.createTextNode(h.typeText)] }),
    el('h1', { cls: 'f-h3', text: h.title })].concat((h.tags || []) as HTMLSpanElement[]) });
}

function pickButton(kind: string, id: string, children: (Node | null)[], cls?: string): HTMLButtonElement {
  return el('button', { cls: 'f-nav-item' + (cls ? ' ' + cls : ''), attrs: { type: 'button', 'data-onto-kind': kind,
                                                                              'data-onto-id': id }, children: children });
}

function count(text: string): HTMLSpanElement {
  return el('span', { cls: 'f-count', text: text });
}

/** 왼쪽 목록 — model = view.ts 의 navModel(summary). */
export function renderNav(box: Element, model: NavModel): void {
  clear(box);
  box.appendChild(el('div', { cls: 'f-nav-heading', text: '지식 유형 ' + model.kinds }));
  model.groups.forEach(function (g) {
    box.appendChild(el('button', { cls: 'f-nav-item fb-onto-group', attrs: { type: 'button', 'data-onto-group': g.key,
      'aria-expanded': 'false' }, children: [icon('folder-close'), el('span', { cls: 'f-grow', text: g.label }), count(String(g.count))] }));
    box.appendChild(el('div', { cls: 'f-col f-gap4 fb-onto-types', attrs: { 'data-onto-group-body': g.key, hidden: 'hidden' },
      children: g.types.map(function (t) {
        return pickButton('type', t.type, [el('span', { cls: 'f-grow', text: t.label }), count(String(t.count))], 'fb-onto-type');
      }) }));
  });
  if (model.erp) {
    box.appendChild(el('div', { cls: 'f-nav-heading f-row-nw', children: [
      document.createTextNode('ERP 정보 종류 ' + model.erp.length), tag('신규', 'primary', { extra: 'f-push' })] }));
    model.erp.forEach(function (t) {
      box.appendChild(pickButton('erp', t.type, [icon(t.icon), el('span', { cls: 'fb-onto-name', text: t.label }),
                                                 t.sub ? el('span', { cls: 'f-small f-push fb-onto-sub', text: t.sub,
                                                                      attrs: { title: t.sub } }) : null]));
    });
  }
  box.appendChild(el('div', { cls: 'f-nav-heading', text: '정의' }));
  model.defs.forEach(function (d) {
    box.appendChild(pickButton(d.kind, 'all', [icon(d.icon), el('span', { cls: 'f-grow', text: d.label }), count(d.count)]));
  });
}

function isPicked(btn: Element, pick: Pick | null | undefined): boolean {
  return !!pick && btn.getAttribute('data-onto-kind') === pick.kind && btn.getAttribute('data-onto-id') === pick.id;
}

/** 고른 줄 표시 — 지식 종류면 그 묶음을 펼친다. */
export function markNav(box: Element, pick: Pick | null | undefined): void {
  box.querySelectorAll('[data-onto-kind]').forEach(function (btn) {
    const on = isPicked(btn, pick);
    btn.classList.toggle('is-selected', on);
    if (on) btn.setAttribute('aria-current', 'page'); else btn.removeAttribute('aria-current');
    if (on && pick?.kind === 'type') {
      const body = btn.closest('[data-onto-group-body]');
      if (body) setGroup(box, body.getAttribute('data-onto-group-body'), true);
    }
  });
}

export function setGroup(box: Element, key: string | null, open: boolean): void {
  const btn = box.querySelector('[data-onto-group="' + key + '"]');
  const body = box.querySelector<HTMLElement>('[data-onto-group-body="' + key + '"]');
  if (!btn || !body) return;
  body.hidden = !open;
  btn.setAttribute('aria-expanded', open ? 'true' : 'false');
}

/** 찾기 칸 — 맞는 줄만. 찾을 말이 있으면 묶음을 펼쳐 맞는 종류를 보인다. */
export function filterNav(box: Element, query: unknown): void {
  const q = String(query || '').trim();
  box.querySelectorAll<HTMLElement>('[data-onto-kind]').forEach(function (btn) { btn.hidden = !matches(btn.textContent, q); });
  box.querySelectorAll<HTMLElement>('[data-onto-group]').forEach(function (btn) {
    const key = btn.getAttribute('data-onto-group');
    const body = box.querySelector('[data-onto-group-body="' + key + '"]');
    const hits = body!.querySelectorAll('[data-onto-kind]:not([hidden])').length;
    btn.hidden = !!q && !hits && !matches(btn.textContent, q);
    if (q) setGroup(box, key, hits > 0);
  });
}

function failNode(f: Fail): HTMLLIElement {
  const need = el('span', { cls: 'f-row f-gap4 fb-onto-need', children: [small('부족한 것')].concat(
    f.missing.map(function (m) { return tag(m.label, 'danger'); }),
    f.erpFix ? [tag('ERP 연결 시 해결', 'primary')] : []) });
  return el('li', { cls: 'f-col f-gap4', children: [
    el('span', { cls: 'f-row-nw f-top', children: [el('span', { cls: 'f-mono f-muted', text: f.id }),
                                                   el('span', { cls: 'f-small', text: f.question })] }), need] });
}

/** 점수 · 막대 · 켜기 전 → 지금. 연결할 곳 한 줄은 `more` 일 때만 누를 수 있다. */
function scoreHead(sc: Score, health: string, more: boolean | undefined): HTMLDivElement {
  return el('div', { cls: 'f-col', children: [
    el('div', { cls: 'f-row', children: [el('span', { cls: 'f-h2 f-num', text: sc.text }), el('span', { cls: 'f-muted', text: '정답' }),
                                         sc.change ? tag(sc.change, 'success', { extra: 'f-push' }) : null] }),
    el('progress', { cls: 'fb-onto-progress', attrs: { max: Math.max(sc.total, 1), value: sc.answered,
                                                       'aria-label': sc.total + '개 중 ' + sc.answered + '개 정답' } }),
    el('span', { cls: 'f-help', text: sc.help + '.' }),
    !health ? null : more ? el('button', { cls: 'fb-onto-link f-small', text: health, attrs: {
      type: 'button', 'data-onto-health': '1', 'data-onto-kind': 'linking', 'data-onto-id': 'all' } })
                          : el('span', { cls: 'f-help', attrs: { 'data-onto-health': '1' }, text: health })] });
}

function erpNote(questions: number): HTMLDivElement {
  return el('div', { cls: 'f-callout f-callout-primary', attrs: { 'data-onto-erp-note': '1' }, children: [
    icon('data-lineage'), el('div', { cls: 'f-small', children: [
      el('div', { cls: 'f-callout-title', text: 'ERP 정보가 필요한 질문 ' + questions }),
      document.createTextNode("주문과 일정 정보를 읽기만 해도 답할 수 있는 질문입니다. AI가 읽을 수 있는 ERP 정보는 '있음'으로 셉니다.")] })] });
}

function leftList(total: number, left: { total: number; rows: Fail[] }): HTMLElement {
  const list = el('section', { cls: 'f-col', attrs: { 'aria-label': '아직 답하지 못하는 질문' }, children: [
    el('div', { cls: 'f-row', children: [el('h2', { cls: 'f-h6', text: '아직 답하지 못하는 질문' }),
                                         small(left.total + '개 중 ' + left.rows.length + '개', 'f-push')] })] });
  if (left.rows.length) list.appendChild(el('ul', { cls: 'f-col f-gap12', children: left.rows.map(failNode) }));
  else list.appendChild(small('지식이 부족한 질문이 없습니다.'));
  list.appendChild(el('button', { cls: 'fb-onto-link f-small', text: total + '개 모두 보기',
                                  attrs: { type: 'button', 'data-onto-kind': 'cq', 'data-onto-id': 'all' } }));
  return list;
}

/** 오른쪽 능력 질문 — 점수 · 막대 · 켜기 전 → 지금 · ERP 재료 안내 · 아직 못 푸는 질문 다섯 · 모두 보기. */
export function renderScore(box: Element, summary: Summary, more?: boolean): void {
  const sc = score(summary.cq);
  const health = healthText(summary, more);
  const left = fails(summary.cq, 5);
  clear(box);
  box.appendChild(scoreHead(sc, health, more));
  if (summary.erp) box.appendChild(erpNote(summary.erp.cq_erp));
  box.appendChild(leftList(sc.total, left));
}

/** 원본 위치 칸(ERP 물건을 고를 때만) — detail = GET /api/brain/ontology/erp/<종류>. null 이면 숨긴다. */
export function renderSource(box: HTMLElement | null, detail: ErpDetail | null | undefined): void {
  if (!box) return;
  clear(box);
  box.hidden = !detail;
  if (!detail) return;
  const src: Partial<ErpSource> = detail.source || {};
  const kv = el('dl', { cls: 'f-kv f-small' });
  [['값', '지금 FOMS 표를 그대로 씁니다. 새로 만든 표는 없습니다.'],
   ['쓰는 방법', detail.actions.length ? '업무 ' + detail.actions.length + '개(지금 있는 기능을 그대로 씀)' : '없음']].forEach(function (row) {
    kv.appendChild(el('dt', { text: row[0] }));
    kv.appendChild(el('dd', { text: row[1] || '—' }));
  });
  const more = details([['원본', src.text],
    ['읽는 방법', src.read_path || detail.read_note], ['변경 이력', src.history]]);
  box.appendChild(el('h2', { cls: 'f-h6', text: '원본 위치: ' + detail.label }));
  box.appendChild(kv);
  if (more) box.appendChild(more);
}
