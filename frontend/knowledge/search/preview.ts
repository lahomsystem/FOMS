/**
 * 찾기 · 지식 목록 오른쪽 미리 보기([data-ds-search-aside]).
 *
 * - show(index): 지금 목록의 그 줄을 GET /api/brain/items/<키>(보기 범위 · 효력은 서버가 건다)로 읽어 요약 · 글 · 값 ·
 *   연결된 지식 수 · [상세 보기] · [수정 제안]을 그린다.
 * - '사용처'는 화면에 data-usage 가 있을 때만(서버가 정한다) GET …/usage 를 같이 읽어 그린다. 없으면 그 칸이 없다.
 * - 앞 · 다음 줄 단추로 목록 안에서 옮기고 onPick(index) 로 표에 알린다. 늦게 온 답은 버린다(차례 번호).
 */

import { clear, el, getJson, type Reply } from '../shell/dom';
import { itemHref } from '../shell/view';
import { icon } from '../shell/icon';
import { tag, typeMark } from './rows';
import type { Context, Detail, Row, Usage } from './types';
import { GRADE_TONES, STATUS_TONES, erpChip, keyFields, label, linkSummary, num, previewPos, rowModel, stepIndex, usageBars } from './view';

/** 목록 화면이 미리 보기에 시키는 일. */
export interface Preview {
  init(ctx: Context, onPick: (index: number) => void): void;
  setRows(keys: string[], rowsByKey: Record<string, Row>): void;
  show(index: number): Promise<void>;
}

interface State {
  ctx: Context | null;
  keys: string[];
  rows: Record<string, Row>;
  index: number;
  seq: number;
  onPick: ((index: number) => void) | null;
}

let body: HTMLElement;
let pos: HTMLElement;
let prev: HTMLButtonElement;
let next: HTMLButtonElement;
let state: State;

function kv(list: HTMLElement, term: string, value: string | Node): void {
  list.appendChild(el('dt', { text: term }));
  const dd = el('dd');
  if (typeof value === 'string') dd.textContent = value;
  else dd.appendChild(value);
  list.appendChild(dd);
}

function head(card: Detail): HTMLElement {
  const it = card.item;
  const ctx = state.ctx!;
  const box = el('div', { cls: 'f-col f-gap4' });
  const info = (ctx.display.types || {})[it.type];
  box.appendChild(typeMark((ctx.icons || {})[it.type] || 'circle',
                                (info ? info.label : it.type) + ' · ' + label(ctx.display, 'layers', it.layer)));
  box.appendChild(el('h2', { cls: 'f-h5', text: (card.labels && card.labels.pref) || it.name }));
  const tags = el('div', { cls: 'f-row f-gap4' });
  tags.appendChild(tag(label(ctx.display, 'statuses', it.status), STATUS_TONES[it.status as string] || ''));
  if (it.open_changes) tags.appendChild(tag('승인 대기 중인 수정 ' + it.open_changes + '건', 'f-tag-minimal f-tag-warning'));
  if (it.stale) tags.appendChild(tag('확인일 지남', 'f-tag-minimal f-tag-warning'));
  box.appendChild(tags);
  return box;
}

function values(card: Detail): HTMLElement {
  const it = card.item;
  const d = state.ctx!.display;
  const list = el('dl', { cls: 'f-kv' });
  keyFields(card.key_fields).forEach(function (f) { kv(list, f.label, f.shown || '—'); });
  kv(list, '브랜드', label(d, 'brands', it.brand));
  const m = rowModel(it, d, state.ctx!.icons);
  const conf = el('span', { cls: 'f-row-nw f-gap4' });
  conf.appendChild(icon(m.confIcon, m.confCls));
  conf.appendChild(document.createTextNode(m.conf));
  kv(list, '신뢰도', conf);
  kv(list, '위험 등급', it.risk_grade ? tag(label(d, 'grades', it.risk_grade), GRADE_TONES[it.risk_grade] || '') : '—');
  const row: Partial<Row> = state.rows[it.key] || {};  // 확인한 사람은 표 줄(checked_by — 점검 2차 w1-12)에서
  kv(list, '마지막 확인', it.checked_at ? it.checked_at + (row.checked_by ? ' · ' + row.checked_by : '') : '없음');
  kv(list, '다음 확인일', it.stale_after || '—');
  return list;
}

function usageBox(usage: Usage): HTMLElement {
  const box = el('div', { cls: 'f-card f-card-compact f-col', attrs: { 'data-ds-preview-usage': '' } });
  const top = el('div', { cls: 'f-row' });
  top.appendChild(el('span', { cls: 'f-h6', text: '사용처(지난 ' + (usage.days === 14 ? '2주' : usage.days + '일') + ')' }));
  top.appendChild(tag('신규', 'f-tag-minimal f-tag-primary f-push'));
  box.appendChild(top);
  const nums = el('div', { cls: 'fb-usage-nums' });
  usageBars(usage.by_reader).forEach(function (bar) {
    const col = el('div', { cls: 'f-col f-gap4' });
    col.appendChild(el('span', { cls: 'f-small f-muted', text: bar.label }));
    col.appendChild(el('span', { cls: 'f-h4 f-num', text: num(bar.n) }));
    nums.appendChild(col);
  });
  box.appendChild(nums);
  if ((usage.erp_links || []).length) {
    box.appendChild(el('span', { cls: 'f-small f-muted', text: '연결된 ERP 항목' }));
    const chips = el('div', { cls: 'f-row f-gap4' });
    usage.erp_links!.forEach(function (link) {
      const c = erpChip(link);
      const chip = el('span', { cls: 'f-chip', attrs: { title: c.note || null } });
      chip.appendChild(icon(c.icon));
      chip.appendChild(document.createTextNode(c.text));
      chips.appendChild(chip);
    });
    box.appendChild(chips);
  }
  return box;
}

function links(card: Detail): HTMLElement {
  const sum = linkSummary(card.links, state.ctx!.display);
  const box = el('div', { cls: 'f-col f-gap4' });
  box.appendChild(el('span', { cls: 'f-h6', text: '연결된 지식 ' + num(sum.total) }));
  const list = el('ul', { cls: 'f-col f-gap4 f-small' });
  sum.rows.forEach(function (r) {
    const li = el('li', { cls: 'f-row-nw f-between' });
    li.appendChild(el('span', { text: r.label }));
    li.appendChild(el('span', { cls: 'f-num f-muted', text: num(r.n) }));
    list.appendChild(li);
  });
  if (!sum.rows.length) list.appendChild(el('li', { cls: 'f-muted', text: '연결 없음' }));
  box.appendChild(list);
  return box;
}

function buttons(key: string): HTMLElement {
  const href = itemHref(state.ctx!.itemBase, key);
  const row = el('div', { cls: 'f-row' });
  const open = el('a', { cls: 'f-btn f-btn-primary', attrs: { href: href } });
  open.appendChild(icon('share'));
  open.appendChild(document.createTextNode('상세 보기'));
  const fix = el('a', { cls: 'f-btn', attrs: { href: href + '#brain-card-propose' } });
  fix.appendChild(icon('edit'));
  fix.appendChild(document.createTextNode('수정 제안'));
  row.appendChild(open);
  row.appendChild(fix);
  return row;
}

function render(card: Detail, usage: Usage | null): void {
  clear(body);
  body.appendChild(head(card));
  if (card.item.text) body.appendChild(el('div', { cls: 'f-quote fb-quote', text: card.item.text }));
  body.appendChild(values(card));
  if (usage) body.appendChild(usageBox(usage));
  body.appendChild(links(card));
  body.appendChild(buttons(card.item.key));
}

function paintPos(): void {
  pos.textContent = previewPos(state.index, state.keys.length);
  prev.disabled = stepIndex(state.index, -1, state.keys.length) < 0;
  next.disabled = stepIndex(state.index, 1, state.keys.length) < 0;
}

/** '쓰인 곳' 답이 제대로 왔을 때만. */
function usageOf(answer: Reply<unknown> | undefined): Usage | null {
  const data = answer && answer.ok ? answer.data as Usage | null : null;
  return data && data.by_reader ? data : null;
}

async function show(index: number): Promise<void> {
  const key = state.keys[index];
  if (key === undefined) return;
  state.index = index;
  paintPos();
  const mine = ++state.seq;
  clear(body);
  body.appendChild(el('p', { cls: 'f-small f-muted', text: '불러오는 중…' }));
  const path = state.ctx!.itemApi + itemHref('', key);
  const wants = [getJson<unknown>(path)];
  if (state.ctx!.usage) wants.push(getJson<unknown>(path + '/usage'));
  const got = await Promise.all(wants);
  if (mine !== state.seq) return;  // 더 늦은 고름이 이미 나갔다
  const card = got[0]!;
  if (!card.ok) {
    clear(body);
    body.appendChild(el('p', { cls: 'fb-status is-error', text: card.error }));
    return;
  }
  render(card.data as Detail, usageOf(got[1]));
}

/** 목록이 바뀌면 — 미리 보기를 비우고 자리 글을 새로. rows = 키 → 표 줄(확인한 사람 등). */
function setRows(keys: string[], rowsByKey: Record<string, Row>): void {
  state.keys = (keys || []).slice();
  state.rows = rowsByKey || {};
  state.index = -1;
  state.seq += 1;
  clear(body);
  body.appendChild(el('div', { cls: 'f-empty', children: [icon('eye-open', 'f-i-20'),
    el('p', { text: state.keys.length ? '목록에서 지식을 누르면 여기에 내용이 나옵니다.' : '표시할 지식이 없습니다.' })] }));
  paintPos();
}

/** 미리 보기 칸을 켠다. */
export function startPreview(aside: HTMLElement): Preview {
  body = aside.querySelector<HTMLElement>('[data-ds-preview]')!;
  pos = aside.querySelector<HTMLElement>('[data-ds-preview-pos]')!;
  prev = aside.querySelector<HTMLButtonElement>('[data-ds-preview-step="-1"]')!;
  next = aside.querySelector<HTMLButtonElement>('[data-ds-preview-step="1"]')!;
  state = { ctx: null, keys: [], rows: {}, index: -1, seq: 0, onPick: null };

  aside.addEventListener('click', function (event) {
    const step = (event.target as Element).closest<HTMLButtonElement>('[data-ds-preview-step]');
    if (!step || step.disabled) return;
    const to = stepIndex(state.index, Number(step.getAttribute('data-ds-preview-step')), state.keys.length);
    if (to < 0) return;
    show(to);
    if (state.onPick) state.onPick(to);
  });

  return {
    init: function (ctx, onPick) { state.ctx = ctx; state.onPick = onPick; },
    setRows: setRows, show: show
  };
}
