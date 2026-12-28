/**
 * 태블릿 작업실에서 카드를 여러 장 고르고, 고른 주문을 일괄 배정 창에 넘긴다.
 *
 * 배정 창은 PC 목록의 고르기 칸을 읽는다. 태블릿에서는 그 목록이 감춰져 있을 뿐 화면에 함께 있으므로, 카드를 고르면 칸도 함께 켠다.
 */
import { ask } from '../../shell/hub';
import { html, setHtml } from '../../shell/html';
import { gallery } from './tablet-gallery-screen';

export const CARD = '.foms-drawing-gallery-card[data-order-id]';

let isOn = false;
let bar: HTMLElement | null = null;
const selectedIds = new Set<string>();

export function isSelecting(): boolean {
  return isOn;
}

function bindBarButton(made: HTMLElement, name: string, onPress: () => void): void {
  made.querySelector(`[${name}]`)!.addEventListener('click', onPress);
}

/** 고른 수와 할 일을 보이는 막대. 문서에 붙여 두고 화면을 갈아 끼워도 다시 쓴다. */
function makeBar(): HTMLElement {
  const made = document.createElement('div');
  made.className = 'foms-tablet-bulk-bar';
  made.setAttribute('role', 'toolbar');
  made.setAttribute('aria-label', '도면 선택 작업');
  setHtml(made, html`
    <span class="foms-tablet-bulk-bar__count"><strong>0</strong>건 선택됨</span>
    <button type="button" class="foms-tablet-bulk-bar__action" data-foms-drawing-select-assign>일괄 배정</button>
    <button type="button" class="foms-tablet-bulk-bar__clear" data-foms-drawing-select-clear>선택 해제</button>`);
  document.body.appendChild(made);
  bindBarButton(made, 'data-foms-drawing-select-assign', assignSelected);
  bindBarButton(made, 'data-foms-drawing-select-clear', exitSelectMode);
  return made;
}

function updateBar(): void {
  if (bar) bar.querySelector('strong')!.textContent = String(selectedIds.size);
}

/** 고르기 칸을 맞춘다. 바뀌었다고 알려야 PC 목록의 고른 수도 따라온다. */
function setCheckbox(box: HTMLInputElement | null, checked: boolean): void {
  if (!box || box.checked === checked) return;
  box.checked = checked;
  box.dispatchEvent(new Event('change', { bubbles: true }));
}

/** 고르기 칸을 모두 고른 카드에 맞춘다. */
function syncCheckboxes(): void {
  document.querySelectorAll<HTMLInputElement>('.order-checkbox').forEach((box) => { setCheckbox(box, selectedIds.has(box.value)); });
}

function setSelected(card: Element, selected: boolean): void {
  const id = card.getAttribute('data-order-id');
  if (!id || selected === selectedIds.has(id)) return;
  if (selected) selectedIds.add(id);
  else selectedIds.delete(id);
  card.classList.toggle('is-selected', selected);
  card.setAttribute('aria-pressed', String(selected));
  setCheckbox(document.querySelector<HTMLInputElement>(`.order-checkbox[value="${id}"]`), selected);
  updateBar();
}

export function toggleCard(card: Element): void {
  setSelected(card, !selectedIds.has(card.getAttribute('data-order-id')!));
}

function enterSelectMode(): void {
  if (!isOn) {
    isOn = true;
    gallery()?.classList.add('is-selecting');
    bar ??= makeBar();
    bar.hidden = false;
  }
  updateBar();
}

/** 길게 누른 카드부터 고르기 시작한다. */
export function startWith(card: Element): void {
  enterSelectMode();
  setSelected(card, true);
}

export function exitSelectMode(): void {
  isOn = false;
  document.querySelectorAll(`${CARD}.is-selected`).forEach((card) => {
    card.classList.remove('is-selected');
    card.setAttribute('aria-pressed', 'false');
  });
  selectedIds.clear();
  syncCheckboxes();
  gallery()?.classList.remove('is-selecting');
  if (bar) bar.hidden = true;
}

function assignSelected(): void {
  if (selectedIds.size === 0) {
    window.alert('카드를 눌러 주문을 선택하세요.');
    return;
  }
  syncCheckboxes();
  const openModal = ask<() => void>('openBatchAssignModal');
  if (typeof openModal === 'function') openModal();
  else window.alert('일괄 배정을 사용할 수 없습니다. 페이지를 새로고침해 주세요.');
}

/** `도면공 일괄 배정` 단추. 고르기를 켜고, 고른 것이 있으면 배정 창을 열고, 고른 것이 없으면 고르기를 끈다. */
export function pressBulkAssign(): void {
  if (!isOn) enterSelectMode();
  else if (selectedIds.size > 0) assignSelected();
  else exitSelectMode();
}
