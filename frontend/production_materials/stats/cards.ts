/** 입력률과 맨 위 숫자 카드를 그린다. */
import { byId, el } from '../lib/dom';
import { T, raw } from '../lib/words';
import type { Stats } from './types';
import { compareWord, num, pct } from './words';

interface Card {
  label: HTMLElement;
  value: string;
  unit: string;
  foot: string;
  footClass?: string;
  valueClass?: string;
}

const withClass = (base: string, extra?: string): string => base + (extra ? ' ' + extra : '');

export function drawCover({ coverage }: Stats): void {
  const { total, done, pct: rate } = coverage;
  const box = byId('fmsCover');
  box.textContent = '';
  box.append(
    T('입력률') + ' ',
    el('b', null, rate == null ? '\u2014' : rate + '%'),
    ' ' + (total ? T('(도면 {total}장 중 {done}장)', { total: num(total), done: num(done) }) : T('(이 기간에 생산을 마친 주문이 없어요)')),
  );
}

function kpi({ label, value, unit, foot, footClass, valueClass }: Card): HTMLElement {
  const box = el('div', 'fms-kpi');
  const v = el('div', withClass('v', valueClass), value);
  if (unit) v.appendChild(el('small', null, ' ' + unit));
  box.append(label, v, el('div', withClass('d', footClass), foot));
  return box;
}

/** 단위와 자재 이름은 사람이 적은 글이라 번역하지 않는다. */
function keepRaw(card: HTMLElement, selector: string): void {
  const node = card.querySelector(selector);
  if (node) raw(node);
}

function materialCard(k: Stats['kpis'][number], word: string): HTMLElement {
  const change = k.change_pct;
  const card = kpi({
    label: raw(el('div', 'l', k.name)),
    value: num(k.total),
    unit: k.unit,
    foot: change == null ? '' : word + ' ' + pct(change),
    footClass: !change ? '' : change > 0 ? 'up' : 'dn',
  });
  keepRaw(card, 'small');
  return card;
}

function etcCard({ etc }: Stats): HTMLElement {
  const card = kpi({ label: el('div', 'l', T('기타')), value: num(etc.total), unit: etc.unit, foot: etc.names.join(' \u00b7 ') });
  keepRaw(card, '.d');
  keepRaw(card, 'small');
  return card;
}

export function drawKpis(d: Stats): void {
  const box = byId('fmsKpis');
  const word = compareWord(d.period.kind);
  box.textContent = '';
  box.append(
    ...d.kpis.map((k) => materialCard(k, word)),
    etcCard(d),
    kpi({ label: el('div', 'l', T('평소보다 많이 쓴 주문')), value: num(d.over_count), unit: T('건'), foot: T('평균의 1.3배 넘음'), valueClass: 'fms-red' }),
  );
}
