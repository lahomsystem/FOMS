/**
 * 계산 칸 맨 위의 '계산 결과'와 접어 둔 '계산식 보기'를 그린다. 셈하고 맞춰 보는 일은 `calc.ts` 와 `compare.ts` 가 한다.
 * 결과는 줄마다 계산 값과 맞춰 본 표시를 한 줄에 보이고, 여섯 줄이 넘으면 '더 보기'로 접는다.
 */
import { el } from '../el';
import type { CalcLine } from './calc';
import { compare, type BomRows, type Compared } from './compare';

const FOLD_AT = 6;
const KIND_NAMES: Record<Compared['kind'], string> = { ok: '같음', warn: '여유', bad: '다름', todo: '시트에 아직 안 친 칸', extra: '시트에만 있는 줄' };
let showAll = false;

type Tone = 'ok' | 'warn' | 'bad' | 'todo';
type Counts = Record<Compared['kind'], number>;

/** 가장 눈여겨볼 것의 색. */
function toneOf(c: Counts): Tone {
  if (c.bad) { return 'bad'; }
  if (c.warn) { return 'warn'; }
  return (c.todo || c.extra) ? 'todo' : 'ok';
}

/** 맞춰 본 결과를 한 줄로 줄인다. `hasRows` 가 거짓이면 시트에 친 자재표가 없는 것이다. */
export function summary(res: Compared[] | null, hasRows: boolean): { text: string; tone: Tone; counts: Counts } {
  const all = res || [];
  const c: Counts = { ok: 0, warn: 0, bad: 0, todo: 0, extra: 0 };
  all.forEach(function (r) { c[r.kind] += 1; });
  const n = all.length - c.extra;
  if (!hasRows) { return { text: '계산 ' + n + '줄 · 시트에 아직 안 침', tone: 'todo', counts: c }; }
  const parts = [n + '줄 중 ' + c.ok + '줄 같음'];
  if (c.warn) { parts.push('여유 ' + c.warn); }
  if (c.bad) { parts.push('다름 ' + c.bad); }
  if (c.todo) { parts.push('아직 안 침 ' + c.todo); }
  if (c.extra) { parts.push('시트에만 ' + c.extra); }
  return { text: parts.join(' · '), tone: toneOf(c), counts: c };
}

function resRow(list: HTMLElement, r: Compared, label: string): void {
  const sub = r.sec === '손잡이';   // 'ㄴ피닉스바 2EA' 는 바로 위 문 줄에 딸린 줄
  const row = list.appendChild(el('div', 'dws-calc-res' + (sub ? ' dws-calc-res-sub' : '') + (r.kind === 'extra' ? ' dws-calc-res-extra' : '')));
  row.appendChild(el('span', 'dws-calc-sec-name', label));
  row.appendChild(el('span', 'dws-calc-val', r.text));
  const chip = row.appendChild(el('span', 'dws-calc-chip dws-calc-chip-' + r.kind, r.note));
  chip.title = KIND_NAMES[r.kind] || '';
}

/** 접혀 있으면 앞의 여섯 줄만 그린다. 칸 이름은 바뀔 때 한 번만 적는다. */
function resRows(list: HTMLElement, res: Compared[]): void {
  let prev: string | null = null;
  res.slice(0, showAll ? undefined : FOLD_AT).forEach(function (r) {
    const sub = r.sec === '손잡이';
    resRow(list, r, (sub || r.sec === prev) ? '' : r.sec);
    if (!sub) { prev = r.sec; }
  });
}

/** '더 보기' · '접기' 단추. 접힌 줄이 몇이고 그 가운데 다른 줄이 몇인지 적는다. */
function moreButton(host: HTMLElement, res: Compared[], again: () => void): HTMLButtonElement {
  const hidden = res.slice(FOLD_AT), bad = hidden.filter(function (r) { return r.kind === 'bad' || r.kind === 'warn'; }).length;
  const more = host.appendChild(el('button', 'dws-calc-more',
    showAll ? '접기' : '더 보기(' + hidden.length + '줄' + (bad ? ' · 다름 ' + bad : '') + ')'));
  more.type = 'button';
  more.setAttribute('aria-expanded', String(showAll));
  more.addEventListener('click', function () { showAll = !showAll; again(); });
  return more;
}

/** 칸 맨 위의 '계산 결과'. `refocus` 는 '더 보기' · '접기'를 눌러 다시 그릴 때만 참이다. */
export function renderTop(host: HTMLElement, lines: CalcLine[], rows: BomRows, refocus = false): void {
  const keep = host.scrollTop || 0;
  host.textContent = '';
  const head = host.appendChild(el('div', 'dws-calc-top-head'));
  head.appendChild(el('strong', 'dws-calc-top-title', '계산 결과'));
  if (!lines.some(function (l) { return !l.head; })) {
    host.appendChild(el('p', 'dws-calc-empty', '아래에 치수와 모듈을 넣으면 계산이 나옵니다.'));
    return;
  }
  const res = compare(lines, rows);
  const sum = summary(res, rows.length > 0);
  head.appendChild(el('span', 'dws-calc-score dws-calc-chip dws-calc-chip-' + sum.tone, sum.text));
  if (rows.orphans) {
    host.appendChild(el('p', 'dws-calc-hint', '머리글 없이 친 줄 ' + rows.orphans + '개는 맞춰 보지 못했습니다. [DOOR] 같은 머리글과 한 글자 상자에 써 주세요.'));
  }
  resRows(host.appendChild(el('div', 'dws-calc-res-list')), res);
  if (res.length > FOLD_AT) {
    const more = moreButton(host, res, function () { renderTop(host, lines, rows, true); });
    // 새로 그린 단추로 초점을 옮기되 칸은 내리지 않는다. 칸이 내려가면 제목과 첫 줄이 가려진다.
    if (refocus) { more.focus({ preventScroll: true }); }
  }
  if (!rows.length) {
    host.appendChild(el('p', 'dws-calc-hint', '시트의 [SR]·[DOOR] 같은 머리글 아래에 줄을 치면 줄마다 맞춰 봅니다.'));
  }
  // 다시 그려도 보던 자리에 그대로 둔다. 접을 때만 맨 위로 올린다. 내려간 자리에 남으면 제목이 가려진다.
  host.scrollTop = (refocus && !showAll) ? 0 : keep;
}

function whyRow(host: HTMLElement, text: string, why: string): void {
  const row = host.appendChild(el('div', 'dws-calc-line'));
  row.appendChild(el('span', 'dws-calc-val', text));
  row.appendChild(el('span', 'dws-calc-why', why));
}

/** 접어 둔 '계산식 보기'. 줄마다 어떻게 셈했는지 적는다. */
export function renderWhy(host: HTMLElement, lines: CalcLine[]): void {
  host.textContent = '';
  if (!lines.length) { host.appendChild(el('p', 'dws-calc-empty', '계산이 나오면 줄마다 계산식을 보여 줍니다.')); return; }
  lines.forEach(function (l) {
    if (l.head) { host.appendChild(el('div', 'dws-calc-head-line', '[' + l.head + ']')); return; }
    whyRow(host, l.text, l.why);
    if (l.ea) { whyRow(host, 'ㄴ피닉스바 ' + l.ea + 'EA', '문 ' + l.q + '짝 ÷ 2 올림'); }
  });
}
