/** 설정의 운임표: 거리를 재는 기준 주소, 거리로 운임을 정하는 다섯 값, 바로 계산해 보는 칸. */

import { add, chip, make } from '../dom';
import { numberInput, textInput } from '../fields';
import type { Origin } from '../types';
import { readWon } from '../words';
import { button, cell, marked, settingBox, valueOf } from './kit';

type Unit = 'km' | '원';

const FIELDS: readonly (readonly [key: string, label: string, unit: Unit])[] = [
  ['free_km', '이 거리 미만은 운임 없음', 'km'],
  ['base', '그 거리부터 기본 운임', '원'],
  ['step_km', '넘은 거리 몇 km마다 더할지', 'km'],
  ['step_pay', '한 번에 더하는 금액', '원'],
  ['round_up_km', '남은 거리가 이만큼 이상이면 한 번 더', 'km'],
];
const FIRST_KM = '85.6';
/** 눌러서 바로 계산해 볼 거리. */
const SAMPLE_KMS = ['79.4', FIRST_KM, '95', '96', '200'];

function originLine(address: string | undefined): HTMLDivElement {
  const box = marked(textInput(address, '기준 주소'), 'data-ip-origin', '기준 주소');
  box.id = 'foms-settle-ip-origin';
  box.setAttribute('data-ip-origin-prev', address || '');
  const label = make('label', '', '기준 주소');
  label.htmlFor = box.id;
  return add(make('div', 's-ip-set-field'), label, box);
}

function freightTable(freight: Record<string, number>): HTMLTableElement {
  const rows = FIELDS.map(([key, label, unit]) => {
    const box = marked(numberInput(freight[key], '처음 값'), 'data-ip-frin', label);
    if (unit === 'km') box.classList.add('s-ip-set-in--km');
    const row = make('tr');
    row.setAttribute('data-ip-fr', key);
    return add(row, cell('', label), cell('num', box, ` ${unit}`));
  });
  const rounding = add(make('tr'), cell('', '거리 소수점'), cell('num', chip('반올림해서 km로 셉니다', 'info')));
  return add(make('table', 's-ip-set-tbl s-ip-set-tbl--fr'), add(make('tbody'), ...rows, rounding));
}

function kmInput(): HTMLInputElement {
  const box = make('input', 's-ip-in s-ip-set-in s-ip-set-km');
  box.type = 'number';
  box.step = '0.1';
  box.min = '0';
  box.value = FIRST_KM;
  box.id = 'foms-settle-ip-ckm';
  box.setAttribute('data-ip-km', '1');
  return box;
}

function sampleButton(km: string): HTMLButtonElement {
  const node = button(km, '', { tone: 'sm' });
  node.setAttribute('data-ip-km-pick', km);
  return node;
}

function calculator(): HTMLDivElement {
  const box = make('div', 's-ip-set-calc');
  box.setAttribute('data-ip-calc', '1');
  const km = kmInput();
  const label = make('label', '', '거리');
  label.htmlFor = km.id;
  const out = make('div', 's-ip-set-out');
  out.setAttribute('data-ip-calc-out', '1');
  out.setAttribute('aria-live', 'polite');
  const line = add(make('div', 's-ip-set-cr'), label, km, ' km', ...SAMPLE_KMS.map(sampleButton));
  return add(box, make('h4', '', '바로 계산해 보기'), line, out);
}

export function freightBox(freight: Record<string, number>, origin: Origin): HTMLElement {
  return add(
    settingBox('③ 운임표', '기준 주소에서 현장까지 자동차 길 거리(편도)로 셉니다. 하루에 한 번, 그날 가장 먼 현장 기준입니다.'),
    originLine(origin.address),
    make('p', 's-ip-set-help', '주소를 바꾸면 거리는 밤에 한 번 다시 잽니다.'),
    freightTable(freight),
    make('p', 's-ip-set-help', '비워 둔 칸은 처음 값으로 셉니다.'),
    calculator(),
  );
}

/** 비웠거나 숫자가 아닌 칸은 뺀다. 뺀 값은 서버가 처음 값으로 센다. */
export function collectFreight(form: ParentNode): Record<string, number> {
  const freight: Record<string, number> = {};
  for (const row of form.querySelectorAll('[data-ip-fr]')) {
    const value = readWon(valueOf(row, 'data-ip-frin'));
    if (value !== null && !Number.isNaN(value)) freight[row.getAttribute('data-ip-fr') ?? ''] = value;
  }
  return freight;
}

/** 주소를 바꾸면 옛 좌표를 비워 서버가 다시 찾게 한다. */
export function collectOrigin(form: ParentNode, saved: Origin): Origin {
  const address = valueOf(form, 'data-ip-origin');
  const same = address === (saved.address || '');
  return { address, lat: same ? saved.lat ?? null : null, lng: same ? saved.lng ?? null : null };
}
