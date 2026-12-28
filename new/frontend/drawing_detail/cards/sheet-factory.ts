/**
 * 도면 장마다 공장을 고르는 칸 [1공장 | 2공장]. 누르면 바로 저장하고, 2공장 장이 있을 때만 몇 장인지 적는다.
 *
 * 칸은 '현재 버전' 도면과 전달 창의 보낼 시트에 있다. 고를 수 있는 사람에게만 서버가 그린다.
 */
import { ask } from '../../shell/hub';

/** 저장한 뒤 서버가 돌려주는 것. 공장 표에는 2공장 장만 들어 있다. */
interface Saved {
  factory_by_key?: Record<string, number> | null;
  factory_by_sheet?: Record<string, number> | null;
  mutation_version?: number | string | null;
}

/** 장을 공장에 옮기고 묻는 창을 띄우는 일(`drawing_base/fix/sheet-factory.ts`). */
interface SheetFactory {
  move(options: {
    orderId: string;
    item: { key?: string; sheet_id?: string; factory: number };
    to: number;
    sub: string;
    anchor: Element;
    before(isWaiting: boolean): void;
    after(result: { data: Saved }): void;
  }): unknown;
}

const PICKER = '[data-dsf-sel]';

let isBusy = false;

function chosenIn(picker: Element): number {
  return Number(picker.querySelector('[data-fac][aria-pressed="true"]')?.getAttribute('data-fac') ?? 1);
}

function choose(picker: Element, factory: number): void {
  picker.querySelectorAll('[data-fac]').forEach((button) => {
    button.setAttribute('aria-pressed', String(Number(button.getAttribute('data-fac')) === factory));
  });
}

function setBusy(isOn: boolean): void {
  isBusy = isOn;
  document.querySelectorAll<HTMLButtonElement>(`${PICKER} [data-fac]`).forEach((button) => { button.disabled = isOn; });
}

/** 글 속의 공장 이름을 색 칩으로 바꿔 적는다. 서버가 그리는 꼴과 같다. */
function writeWithChips(line: Element, text: string): void {
  line.textContent = '';
  line.append(...text.split(/([12]공장)/).filter(Boolean).map((part) => {
    if (!/^[12]공장$/.test(part)) return part;
    const chip = document.createElement('em');
    chip.className = `foms-fac foms-fac--${part.charAt(0)}`;
    chip.textContent = part;
    return chip;
  }));
}

/** 장마다의 공장을 세어 적는다. 2공장 장이 없으면 줄을 감춘다. */
function writeCounts(selector: string, head: string, factories: number[]): void {
  const line = document.querySelector<HTMLElement>(selector);
  if (!line) return;
  const counts = [1, 2].map((factory) => ({ factory, count: factories.filter((each) => each === factory).length }));
  const text = counts.filter(({ count }) => count).map(({ factory, count }) => `${factory}공장 ${count}장`).join(' · ');
  writeWithChips(line, head + text);
  line.hidden = !factories.includes(2);
}

function showCurrentCounts(): void {
  writeCounts('[data-dsf-split]', ' · ', Array.from(document.querySelectorAll(`${PICKER}[data-key]`), chosenIn));
}

/** 보낼 시트의 공장. 고르는 칸이 없는 시트는 2공장 표시가 붙었는지로 안다. */
function factoryOfPending(box: Element): number {
  const cell = box.closest('.col-6') ?? box.parentElement;
  const picker = cell?.querySelector(PICKER);
  if (picker) return chosenIn(picker);
  return cell?.querySelector('.dsf-chip') ? 2 : 1;
}

function showSendCounts(): void {
  const picked = Array.from(document.querySelectorAll<HTMLInputElement>('.dw-pending-checkbox')).filter((box) => box.checked);
  writeCounts('[data-dsf-send]', `보낼 도면 ${picked.length}장 — `, picked.map(factoryOfPending));
}

/** 서버가 돌려준 표로 화면의 칸을 모두 맞춘다. 같은 시트가 '현재 버전'과 전달 창에 함께 있을 수 있다. */
function showSaved(saved: Saved): void {
  const byKey = saved.factory_by_key ?? {};
  const bySheet = saved.factory_by_sheet ?? {};
  document.querySelectorAll(PICKER).forEach((picker) => {
    const key = picker.getAttribute('data-key');
    const factory = key ? byKey[key] : bySheet[picker.getAttribute('data-sheet-id') ?? ''];
    choose(picker, Number(factory) === 2 ? 2 : 1);
  });
  showCurrentCounts();
  showSendCounts();
}

/** 공장을 저장하면 주문의 판 번호가 오른다. 같은 화면의 제품 취소와 한 장 빼기가 옛 번호를 보내 거절당하지 않게 맞춘다. */
function updateVersion(orderId: string, version: Saved['mutation_version']): void {
  if (version == null || version === '') return;
  document.querySelectorAll('[data-mutation-version]').forEach((element) => {
    if (element.getAttribute('data-order-id') === orderId) element.setAttribute('data-mutation-version', String(version));
  });
}

function save(sheetFactory: SheetFactory, picker: Element, button: HTMLElement, to: number): void {
  const key = picker.getAttribute('data-key');
  const orderId = picker.getAttribute('data-order-id') ?? '';
  sheetFactory.move({
    orderId,
    item: key ? { key, factory: to } : { sheet_id: picker.getAttribute('data-sheet-id') ?? '', factory: to },
    to,
    sub: picker.getAttribute('data-label') ?? '',
    anchor: picker,
    before: (isWaiting) => {
      setBusy(isWaiting);
      // 잠긴 단추는 초점을 잃으므로 풀 때 돌려준다.
      if (!isWaiting) button.focus();
    },
    after: ({ data }) => {
      updateVersion(orderId, data.mutation_version);
      showSaved(data);
    },
  });
}

function onClick(event: Event): void {
  if (!(event.target instanceof Element)) return;
  // [전체 해제]는 체크를 코드로 바꿔 change 가 나지 않는다. 바뀐 뒤에 센다.
  if (event.target.closest('#dw-pending-select-toggle')) window.setTimeout(showSendCounts, 0);
  const button = event.target.closest<HTMLElement>(`${PICKER} [data-fac]`);
  const picker = button?.closest(PICKER);
  const sheetFactory = ask<SheetFactory>('FomsSheetFactory');
  if (!button || !picker || isBusy || !sheetFactory) return;
  const to = Number(button.getAttribute('data-fac'));
  if (chosenIn(picker) === to) return;
  event.preventDefault();
  save(sheetFactory, picker, button, to);
}

export function startSheetFactory(): void {
  document.addEventListener('click', onClick);
  document.addEventListener('change', (event) => {
    if (event.target instanceof Element && event.target.classList.contains('dw-pending-checkbox')) showSendCounts();
  });
}
