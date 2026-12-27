/**
 * 휴대폰과 터치 태블릿에서 고르기 칸(`select.foms-select`, `select[data-sheet]`)을 누르면 아래에서 올라오는 창으로 고른다.
 * 값은 원래 `<select>` 에 넣고 input · change 를 알리므로 화면의 코드는 그대로 돈다. `data-no-sheet` 를 붙인 칸은 뺀다.
 *
 * 터치는 touchend 를, 마우스와 펜은 mousedown 을 막는다. iOS 사파리는 `<select>` 에 초점이 가면 자체 고르기 창을 띄우기 때문이다.
 */

export {}; // 따로 묶이는 모듈이어서 이름이 바깥에 새지 않게 한다

interface Panel {
  sheet: HTMLElement;
  backdrop: HTMLElement;
  title: HTMLElement;
  body: HTMLElement;
}

const small = window.matchMedia('(max-width: 991.98px), (pointer: coarse)');
const coarse = window.matchMedia('(pointer: coarse)');
const TAP_SLOP_PX = 10; // 이보다 많이 움직였으면 화면을 밀려던 것으로 본다
const SKIP_MOUSE_MS = 700; // 터치로 연 뒤에 브라우저가 흉내 내는 mousedown 이 오는 동안
const MARKUP = '<div class="foms-msel-sheet__grip"></div>'
  + '<div class="foms-msel-sheet__head"><span class="foms-msel-sheet__title"></span>'
  + '<button type="button" class="foms-msel-sheet__close" aria-label="닫기">✕</button></div>'
  + '<div class="foms-msel-sheet__body" role="listbox"></div>';

let panel: Panel | null = null;
let current: HTMLSelectElement | null = null;
let touched: { select: HTMLSelectElement; x: number; y: number } | null = null;
let touchOpenAt = 0;

/** 눌린 자리의 고르기 칸 가운데 이 창으로 고를 것. */
function targetOf(event: Event): HTMLSelectElement | null {
  const from = event.target as Element | null;
  const select = from && from.closest ? from.closest('select') : null;
  if (!select || select.multiple || select.disabled || select.hasAttribute('data-no-sheet')) return null;
  if (!select.classList.contains('foms-select') && !select.hasAttribute('data-sheet')) return null;
  const visible = select.offsetParent !== null && !select.classList.contains('d-none');
  return visible ? select : null;
}

function escId(id: string): string {
  if (window.CSS && CSS.escape) return CSS.escape(id);
  return id.replace(/([^\w-])/g, '\\$1');
}

function ensurePanel(): Panel {
  if (panel) return panel;
  const backdrop = document.createElement('div');
  backdrop.className = 'foms-msel-backdrop';
  backdrop.hidden = true;
  const sheet = document.createElement('div');
  sheet.className = 'foms-msel-sheet';
  sheet.hidden = true;
  sheet.innerHTML = MARKUP;
  document.body.appendChild(backdrop);
  document.body.appendChild(sheet);
  const title = sheet.querySelector<HTMLElement>('.foms-msel-sheet__title')!;
  const body = sheet.querySelector<HTMLElement>('.foms-msel-sheet__body')!;
  backdrop.addEventListener('click', close);
  sheet.querySelector('.foms-msel-sheet__close')!.addEventListener('click', close);
  panel = { sheet, backdrop, title, body };
  return panel;
}

const textOf = (element: Element | null): string => element?.textContent?.trim() ?? '';

function labelFor(select: HTMLSelectElement): string {
  const bound = select.id ? textOf(document.querySelector(`label[for="${escId(select.id)}"]`)) : '';
  if (bound) return bound;
  const wrap = select.closest(".foms-field, .mb-3, .form-group, .field, td, [class*='col-']");
  return textOf(wrap ? wrap.querySelector('label') : null) || select.getAttribute('aria-label') || '선택';
}

function choose(select: HTMLSelectElement, value: string): void {
  if (select.value !== value) {
    select.value = value;
    select.dispatchEvent(new Event('input', { bubbles: true }));
    select.dispatchEvent(new Event('change', { bubbles: true }));
  }
  close();
}

function optionButton(select: HTMLSelectElement, option: HTMLOptionElement): HTMLButtonElement {
  const item = document.createElement('button');
  item.type = 'button';
  const active = option.value === select.value ? ' is-active' : '';
  item.className = `foms-msel-opt${active}${option.disabled ? ' is-disabled' : ''}`;
  item.setAttribute('role', 'option');
  item.textContent = option.textContent;
  if (!option.disabled) item.addEventListener('click', () => { choose(select, option.value); });
  return item;
}

function open(select: HTMLSelectElement): void {
  const { sheet, backdrop, title, body } = ensurePanel();
  // 초점이 이미 갔으면 iOS 자체 고르기 창과 겹치므로 뗀다.
  select.blur();
  current = select;
  title.textContent = labelFor(select);
  body.innerHTML = '';
  Array.from(select.options).forEach((option) => { body.appendChild(optionButton(select, option)); });
  sheet.hidden = false;
  backdrop.hidden = false;
  document.body.classList.add('foms-msel-open');
  const active = body.querySelector('.foms-msel-opt.is-active');
  if (active && active.scrollIntoView) active.scrollIntoView({ block: 'center' });
}

function close(): void {
  if (panel) {
    panel.sheet.hidden = true;
    panel.backdrop.hidden = true;
  }
  document.body.classList.remove('foms-msel-open');
  // 터치 기기에서 초점을 돌려주면 iOS 고르기 창이 다시 뜬다.
  if (current && !coarse.matches) current.focus({ preventScroll: true });
  current = null;
}

function onPointer(event: MouseEvent): void {
  if (!small.matches || Date.now() - touchOpenAt < SKIP_MOUSE_MS) return;
  const select = targetOf(event);
  if (!select) return;
  event.preventDefault();
  open(select);
}

function onTouchStart(event: TouchEvent): void {
  touched = null;
  const touch = event.touches?.length === 1 ? event.touches[0] : undefined;
  if (!small.matches || !touch) return;
  const select = targetOf(event);
  if (select) touched = { select, x: touch.clientX, y: touch.clientY };
}

function onTouchEnd(event: TouchEvent): void {
  const started = touched;
  touched = null;
  const touch = started && event.changedTouches ? event.changedTouches[0] : undefined;
  if (!started || !touch) return;
  if (Math.abs(touch.clientX - started.x) > TAP_SLOP_PX || Math.abs(touch.clientY - started.y) > TAP_SLOP_PX) return;
  // 여기서만 막는다. touchstart 를 막으면 고르기 칸에서 시작해 화면을 밀 수 없다.
  event.preventDefault();
  touchOpenAt = Date.now();
  open(started.select);
}

function onKey(event: KeyboardEvent): void {
  if (!small.matches) return;
  const select = targetOf(event);
  if (!select) return;
  if (event.key === 'Enter' || event.key === ' ' || event.key === 'Spacebar') {
    event.preventDefault();
    open(select);
  }
}

function onEscape(event: KeyboardEvent): void {
  if (event.key === 'Escape' && panel && !panel.sheet.hidden) close();
}

document.addEventListener('touchstart', onTouchStart, { passive: true });
document.addEventListener('touchend', onTouchEnd, { passive: false });
document.addEventListener('mousedown', onPointer);
document.addEventListener('keydown', onKey);
document.addEventListener('keydown', onEscape);
