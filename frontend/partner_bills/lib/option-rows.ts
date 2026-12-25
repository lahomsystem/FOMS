/** 고른 옵션과 커스텀을 한 줄씩 보인다. 수와 위치를 고치고 지울 수 있다. */
import { button, el } from './dom';

export type OptionLine = { key: string; name: string; qty: string; memo: string; unit?: string; only?: string[] };
export type Custom = { text: string };
/** 품목 하나에 고른 것. `state` 는 '' · 'none' · 'later' · 'chosen' 가운데 하나다. */
export type Chosen = { state: string; lines: OptionLine[]; customs: Custom[] };

type Redraw = () => void;

export function lineRow(item: Chosen, line: OptionLine, i: number, redraw: Redraw): HTMLElement {
  const row = el('div', 'pp-optline');
  row.appendChild(el('span', 'pp-optline__name', line.name));
  const qty = el('span', 'pp-optline__qty');
  const minus = button(null, '−', line.name + ' 수 줄이기');
  const plus = button(null, '+', line.name + ' 수 늘리기');
  minus.addEventListener('click', function () { line.qty = String(Math.max(1, (parseFloat(line.qty) || 1) - 1)); redraw(); });
  plus.addEventListener('click', function () { line.qty = String(Math.min(999, (parseFloat(line.qty) || 1) + 1)); redraw(); });
  qty.appendChild(minus);
  qty.appendChild(el('b', null, line.qty));
  qty.appendChild(plus);
  row.appendChild(qty);
  row.appendChild(el('span', 'pp-optline__unit', line.unit || '개'));
  const memo = el('input', 'pp-optline__memo');
  memo.value = line.memo || '';
  memo.maxLength = 60;
  memo.placeholder = '위치(선택)';
  memo.addEventListener('input', function () { line.memo = memo.value; });
  row.appendChild(memo);
  const del = button('pp-optline__del', '✕', line.name + ' 지우기');
  del.addEventListener('click', function () { item.lines.splice(i, 1); fixState(item); redraw(); });
  row.appendChild(del);
  return row;
}

export function customRow(item: Chosen, custom: Custom, i: number, redraw: Redraw): HTMLElement {
  const row = el('div', 'pp-optline pp-optline--custom');
  row.appendChild(el('span', 'pp-optline__name', '커스텀'));
  const text = el('input', 'pp-optline__memo');
  text.value = custom.text || '';
  text.maxLength = 200;
  text.placeholder = '무엇을 어떻게 할지 적어 주세요';
  text.addEventListener('input', function () { custom.text = text.value; });
  row.appendChild(text);
  const del = button('pp-optline__del', '✕', '커스텀 지우기');
  del.addEventListener('click', function () { item.customs.splice(i, 1); fixState(item); redraw(); });
  row.appendChild(del);
  return row;
}

/** 다 지웠으면 아직 안 고른 것으로 돌린다. */
export function fixState(item: Chosen): void {
  if (item.state === 'chosen' && !item.lines.length && !item.customs.length) item.state = '';
}

/** 고른 것을 모두 그리고 맨 아래에 고르기 단추를 둔다. `special` 은 '옵션 없음'처럼 옵션 대신 고르는 말이다. */
export function drawChosen(box: HTMLElement, item: Chosen, special: Record<string, string>, redraw: Redraw, pick: () => void): void {
  const instead = special[item.state];
  if (instead) {
    const row = el('div', 'pp-optline pp-optline--special');
    row.appendChild(el('span', 'pp-optline__name', instead));
    box.appendChild(row);
  }
  item.lines.forEach(function (line, i) { box.appendChild(lineRow(item, line, i, redraw)); });
  item.customs.forEach(function (c, i) { box.appendChild(customRow(item, c, i, redraw)); });
  const more = button('pp-optmore', item.state ? '+ 옵션 더 고르기' : '+ 옵션 고르기');
  more.addEventListener('click', pick);
  box.appendChild(more);
}

export function hasBlankCustom(item: Chosen): boolean {
  return item.customs.some(function (c) { return !(c.text || '').trim(); });
}

/** 서버로 보낼 꼴. */
export function toSend(item: Chosen): { state: string; lines: object[]; customs: Custom[] } {
  return { state: item.state,
    lines: item.lines.map(function (l) { return { key: l.key, name: l.name, qty: l.qty, memo: (l.memo || '').trim() }; }),
    customs: item.customs.map(function (c) { return { text: (c.text || '').trim() }; }) };
}
