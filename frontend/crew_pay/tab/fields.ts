/** 작은 입력 창과 설정 화면이 함께 쓰는 입력 칸. */

import { add, make } from './dom';
import { groupDigits } from './number-box';

type Value = string | number | null | undefined;

const FORM_TAGS = ['INPUT', 'SELECT', 'TEXTAREA'];
let fieldCount = 0;

function inputOf(kind: 'num' | 'text' | 'date' | 'month', value: Value, placeholder: string): HTMLInputElement {
  const box = make('input', `s-ip-in s-ip-in--${kind}`);
  box.type = kind === 'num' ? 'text' : kind;
  if (kind === 'num') box.inputMode = 'numeric';
  box.value = String(value ?? '');
  if (placeholder) box.placeholder = placeholder;
  return box;
}

export function textInput(value: Value, placeholder = ''): HTMLInputElement {
  return inputOf('text', value, placeholder);
}

export function dateInput(value: Value, placeholder = ''): HTMLInputElement {
  return inputOf('date', value, placeholder);
}

export function monthInput(value: Value): HTMLInputElement {
  return inputOf('month', value, '');
}

/** 쉼표를 넣지 않는 숫자 칸. 주문 번호에 쓴다. */
export function plainNumberInput(value: Value, placeholder = ''): HTMLInputElement {
  return inputOf('num', value, placeholder);
}

/** 치는 동안 천 단위 쉼표가 들어가는 숫자 칸. */
export function numberInput(value: Value, placeholder = ''): HTMLInputElement {
  const box = plainNumberInput(value, placeholder);
  groupDigits(box);
  return box;
}

export function textArea(value: Value, placeholder = ''): HTMLTextAreaElement {
  const box = make('textarea', 's-ip-in s-ip-in--area');
  box.rows = 3;
  box.value = String(value ?? '');
  if (placeholder) box.placeholder = placeholder;
  return box;
}

/** 이름표를 칸에 잇는다. 이름표를 눌러도 그 칸으로 간다. */
function labelFor(box: HTMLElement, text: string): HTMLLabelElement {
  if (!box.id) {
    fieldCount += 1;
    box.id = `foms-settle-ip-f${fieldCount}`;
  }
  const label = make('label', 's-ip-fld-lb', text);
  label.htmlFor = box.id;
  return label;
}

/** 이름표 아래에 칸과 단위를 둔 한 덩어리. 통째로 숨길 수 있다. */
export function field(text: string, box: HTMLElement, unit = ''): HTMLDivElement {
  const label = FORM_TAGS.includes(box.tagName) ? labelFor(box, text) : make('div', 's-ip-fld-lb', text);
  const row = add(make('div', 's-ip-fld-row'), box, unit && make('span', 's-ip-unit', unit) || null);
  return add(make('div', 's-ip-fld'), label, row);
}

/** 칸 아래의 작은 설명. `blocked` 면 저장을 막은 까닭이라 빨갛게 보인다. */
export function fieldHelp(text = '', blocked = false): HTMLParagraphElement {
  return make('p', `s-ip-fld-help${blocked ? ' is-need' : ''}`, text);
}

/** 하나만 고르는 칸. */
export function radio(name: string, value: string, text: string, checked = false): HTMLLabelElement {
  const box = make('input');
  box.type = 'radio';
  box.name = name;
  box.value = value;
  box.checked = checked;
  return add(make('label', 's-ip-mode'), box, make('span', '', text));
}

export const checkedIn = (box: ParentNode): string => box.querySelector<HTMLInputElement>('input:checked')?.value ?? '';
