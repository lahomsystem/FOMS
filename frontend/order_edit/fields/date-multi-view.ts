/** 폰에서 날짜 입력 칸 대신 보여 주는 보기 칸. */

export interface Picker {
  calendarContainer: HTMLElement;
  input: DateInput;
  isOpen: boolean;
  latestSelectedDateObj?: Date;
  currentYearElement?: HTMLInputElement;
  /** 마지막으로 자판으로 움직였는지. 손가락으로 누르면 꺼진다. */
  _erpByKeyboard?: boolean;
  open(): void;
  close(): void;
  clear(triggerChange: boolean, toInitial: boolean): void;
}

export type DateInput = HTMLInputElement & { _flatpickr?: Picker; _erpDateView?: HTMLElement };
/** 보기 칸과 그 안의 값 자리, 자리 글 자리. */
interface View {
  view: HTMLElement;
  valueEl: HTMLElement;
  holder: HTMLElement;
}

// 브라우저의 input 에는 늘 value 의 읽기 · 쓰기가 있다.
const INPUT_VALUE = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value') as Required<PropertyDescriptor>;
export const DAY = '.flatpickr-day:not(.prevMonthDay):not(.nextMonthDay)';
let seq = 0;

/** 칸 이름 label 은 for= 로 이어진 것이고, 없으면 칸을 감싼 줄(두 겹까지)의 첫 label 이다(항목 칸은 for 가 없다). */
function findLabel(input: DateInput): HTMLLabelElement | null {
  if (input.id && input.isConnected) {
    const byFor = document.querySelector<HTMLLabelElement>('label[for="' + input.id + '"]');
    if (byFor) return byFor;
  }
  let box = input.parentElement;
  for (let depth = 0; box && depth < 2; depth += 1, box = box.parentElement) {
    const label = box.querySelector('label');
    if (label) return label;
  }
  return null;
}

/** 열린 달력의 날짜 칸에 포커스(고른 날 → 오늘 → 그 달 첫날). 그다음 화살표 · Enter · Escape 는 flatpickr 가 받는다. */
export function focusDay(fp: Picker): void {
  const cal = fp.calendarContainer;
  const day = cal.querySelector<HTMLElement>(DAY + '.selected') || cal.querySelector<HTMLElement>(DAY + '.today')
    || cal.querySelector<HTMLElement>(DAY);
  if (day) day.focus();
}

/** 입력 칸의 foms- 모양을 이어받은 빈 보기 칸을 만든다. */
function buildView(input: DateInput): View {
  seq += 1;
  const view = document.createElement('div');
  view.className = input.className.split(/\s+/).filter(function (c) { return /^foms-/.test(c); })
    .concat('erp-fp-view').join(' ');
  view.setAttribute('role', 'button');
  view.setAttribute('aria-expanded', 'false');
  view.tabIndex = 0;
  const valueEl = document.createElement('span');
  valueEl.id = 'erp-fp-value-' + seq;
  // 빈 칸의 자리 글은 보이기만 한다. 화면 읽기는 값으로 읽지 않는다.
  const holder = document.createElement('span');
  holder.className = 'erp-fp-placeholder';
  holder.setAttribute('aria-hidden', 'true');
  view.appendChild(valueEl);
  view.appendChild(holder);
  return { view: view, valueEl: valueEl, holder: holder };
}

// 글은 저장 값 그대로(쉼표로 이은 날짜들)다. 날짜 하나(쉼표 포함)는 한 덩어리(.erp-fp-date 는 줄을 안 꺾는다)라
// 칸이 좁으면 ', ' 뒤에서만 다음 줄로 간다. 날짜 가운데가 꺾이거나 쉼표가 줄 맨 앞에 오지 않는다.
function drawValue(input: DateInput, parts: View): void {
  const { view, valueEl, holder } = parts;
  const value = String(INPUT_VALUE.get.call(input) || '').trim();
  valueEl.textContent = '';
  holder.textContent = value ? '' : (input.getAttribute('placeholder') || '');
  view.classList.toggle('is-empty', !value);
  if (!value) return;
  const dates = value.split(', ');
  dates.forEach(function (part, i) {
    if (i) valueEl.appendChild(document.createTextNode(' '));
    const span = document.createElement('span');
    span.className = 'erp-fp-date';
    span.textContent = i < dates.length - 1 ? part + ',' : part;
    valueEl.appendChild(span);
  });
}

// 이 칸 값을 쓰는 곳이 여럿이다(달력 · 서버 값 채우기 erpLoadStructured · 작성 중 복원).
// 어디서 value 를 써도 보기 칸이 따라오게 이 칸의 value 쓰기에 다시 그리기를 잇는다(읽기 · 쓰기 자체는 원래 그대로다).
function followValue(input: DateInput, render: () => void): void {
  Object.defineProperty(input, 'value', {
    configurable: true,
    get: function () { return INPUT_VALUE.get.call(this); },
    set: function (next) { INPUT_VALUE.set.call(this, next); render(); }
  });
}

function bindViewEvents(input: DateInput, view: HTMLElement, label: HTMLLabelElement | null): void {
  function openPicker(byKeyboard: boolean): void {
    const fp = input._flatpickr;
    if (!fp) return;
    fp.open();
    if (byKeyboard && fp.isOpen) focusDay(fp);
  }
  view.addEventListener('click', function () { openPicker(false); });
  view.addEventListener('keydown', function (e) {
    const fp = input._flatpickr;
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      openPicker(true);
    } else if (fp && fp.isOpen && e.key === 'Escape') {
      e.preventDefault();
      fp.close();
    } else if (fp && fp.isOpen && e.key.indexOf('Arrow') === 0) {
      e.preventDefault();
      focusDay(fp);
    }
  });
  // for= 로 이어진 이름을 누르면 PC 처럼 달력이 열린다(숨은 입력 칸은 포커스를 못 받는다).
  if (label && label.htmlFor && label.htmlFor === input.id) {
    label.addEventListener('click', function (e) {
      e.preventDefault();
      openPicker(false);
    });
  }
}

/** 폰: 입력 칸 대신 보이는 보기 칸. 값은 늘 입력 칸 value 를 그대로 비춘다. */
export function mountView(input: DateInput): HTMLElement {
  const parts = buildView(input);
  const view = parts.view;
  const label = findLabel(input);
  if (label) {
    if (!label.id) label.id = 'erp-fp-label-' + seq;
    view.setAttribute('aria-labelledby', label.id + ' ' + parts.valueEl.id);
  }
  function render(): void { drawValue(input, parts); }
  followValue(input, render);
  bindViewEvents(input, view, label);
  input.classList.add('erp-fp-src');
  input.insertAdjacentElement('afterend', view);
  input._erpDateView = view;
  render();
  return view;
}
