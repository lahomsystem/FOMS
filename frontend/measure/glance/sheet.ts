/** 휴대폰 목록의 줄을 누르면 아래 창에 그 주문 카드를 보여 준다. 카드는 새로 만들지 않고 원래 있던 것을 옮겨 왔다가 돌려놓는다. */
import { closeBigPhoto } from '../../shell/shared-scripts';
import { readQuery } from './address';
import { reveal } from './reveal';
import { blockBehind, freeBehind } from './sheet-behind';
import { decorate } from './sheet-card';
import { dropFocusParam, keepBase, replaceSheet, sheetIn, stateWith, unkeep } from './sheet-history';
import { goOf, managerOf, OPEN_CLASS, rowCheck, rowOf, sheetEl, siblingsOf, st } from './sheet-state';

function viewerOpen(): boolean {
  const viewer = document.getElementById('global-image-viewer');
  return viewer !== null && viewer.style.display !== 'none' && viewer.getAttribute('aria-hidden') !== 'true';
}

function focusClose(sheet: Element | null): void {
  sheet?.querySelector<HTMLElement>('.foms-meas-sheet__ibtn[data-meas-sheet-close]')?.focus({ preventScroll: true });
}

/** 창 안의 체크를 목록 줄의 체크와 같게 한다. */
function syncCheck(): void {
  const check = sheetEl()?.querySelector<HTMLButtonElement>('[data-meas-sheet-check]');
  if (!check || !st.id) return;
  const btn = rowCheck(st.id);
  const on = btn?.getAttribute('aria-pressed') === 'true';
  check.setAttribute('aria-pressed', on ? 'true' : 'false');
  check.disabled = !btn || btn.disabled;
  const label = check.querySelector('[data-meas-sheet-check-state]');
  if (label) label.textContent = on ? '다녀옴' : '아직';
}

/** 카드와 체크를 원래 자리로 돌려놓는다. */
function putBack(): void {
  const sheet = sheetEl();
  const check = sheet?.querySelector('[data-meas-sheet-check]');
  const slot = sheet?.querySelector('[data-meas-sheet-body] [data-meas-sheet-slot]');
  if (check && slot) slot.before(check);
  if (st.card && st.marker?.parentNode) st.marker.replaceWith(st.card);
  if (st.id) goOf(st.id)?.classList.remove('is-open');
  st.card = null;
  st.marker = null;
}

function fillBar(sheet: Element, row: Element): void {
  const siblings = siblingsOf(row);
  const at = siblings.indexOf(row);
  const manager = sheet.querySelector('[data-meas-sheet-mgr]');
  if (manager) manager.textContent = `${managerOf(row)} 담당`;
  const place = sheet.querySelector('[data-meas-sheet-pos]');
  if (place) place.textContent = `${at + 1} / ${siblings.length}`;
  const prev = sheet.querySelector<HTMLButtonElement>('[data-meas-sheet-step="-1"]');
  const next = sheet.querySelector<HTMLButtonElement>('[data-meas-sheet-step="1"]');
  if (prev) prev.disabled = at <= 0;
  if (next) next.disabled = at >= siblings.length - 1;
}

function bringCard(sheet: Element, card: Element, id: string): void {
  putBack();
  const marker = document.createComment(`meas-card-${id}`);
  card.before(marker);
  sheet.querySelector('[data-meas-sheet-slot]')?.appendChild(card);
  decorate(card, sheet);
  st.card = card;
  st.marker = marker;
  st.id = id;
  const body = sheet.querySelector('[data-meas-sheet-body]');
  if (body) body.scrollTop = 0;
}

/** 아래 창에 그 주문 카드를 보인다. 방문 기록은 건드리지 않는다. */
function show(id: string, moveFocus = true): boolean {
  const sheet = sheetEl();
  const row = rowOf(id);
  const card = document.getElementById(`meas-card-${id}`);
  if (!sheet || !row || !card) return false;
  if (st.id !== id) bringCard(sheet, card, id);
  goOf(id)?.classList.add('is-open');
  fillBar(sheet, row);
  syncCheck();
  sheet.hidden = false;
  document.documentElement.classList.add(OPEN_CLASS);
  blockBehind(sheet);
  if (moveFocus) focusClose(sheet);
  return true;
}

function open(id: string): void {
  const wasOpen = st.id !== null;
  if (!show(id)) return;
  try {
    if (!wasOpen) keepBase();
    window.history[wasOpen ? 'replaceState' : 'pushState'](stateWith(id), '');
    st.pushed = true;
  } catch (error) {
    // 뒤로 가기로는 못 닫지만 닫기 단추로 닫을 수 있다.
    console.warn('방문 기록을 남기지 못했습니다.', error);
    st.pushed = false;
  }
}

function close(fromPop: boolean): void {
  if (!st.id) return;
  const id = st.id;
  const sheet = sheetEl();
  putBack();
  st.id = null;
  if (sheet) sheet.hidden = true;
  document.documentElement.classList.remove(OPEN_CLASS);
  freeBehind();
  // 이전 · 다음으로 넘기다가 접힌 묶음이나 다른 탭의 줄에 와 있을 수 있다.
  reveal(id, { scroll: false });
  const go = goOf(id);
  go?.focus({ preventScroll: true });
  go?.scrollIntoView({ block: 'nearest' });
  if (!fromPop && st.pushed && sheetIn(window.history.state)) {
    st.expectPop = true;
    window.history.back();
  }
  st.pushed = false;
}

/** 넘기는 단추가 끝에서 꺼지면 초점이 사라지므로 닫기 단추로 옮긴다. */
function keepFocus(): void {
  const active = document.activeElement;
  if (!active || active === document.body || ('disabled' in active && active.disabled)) focusClose(sheetEl());
}

/** 같은 담당의 이전(-1) · 다음(1) 주문으로 넘긴다. */
function step(dir: number): void {
  const row = st.id ? rowOf(st.id) : null;
  if (!row) return;
  const siblings = siblingsOf(row);
  const id = siblings[siblings.indexOf(row) + dir]?.getAttribute('data-meas-glance-row');
  if (!id) return;
  show(id, false);
  if (st.pushed) replaceSheet(id);
  keepFocus();
}

function openPressedRow(event: MouseEvent, go: Element): void {
  // 새 탭으로 여는 누름은 그대로 둔다.
  if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey) return;
  event.preventDefault();
  open(go.getAttribute('data-meas-glance-go') || '');
}

function press(event: MouseEvent): void {
  if (!(event.target instanceof Element)) return;
  const go = event.target.closest('[data-meas-glance-go]');
  if (go) {
    openPressedRow(event, go);
    return;
  }
  if (!st.id || !event.target.closest('[data-meas-sheet]')) return;
  if (event.target.closest('[data-meas-sheet-close]')) {
    event.preventDefault();
    close(false);
    return;
  }
  const stepBtn = event.target.closest<HTMLButtonElement>('[data-meas-sheet-step]');
  if (stepBtn) {
    if (!stepBtn.disabled) step(Number(stepBtn.getAttribute('data-meas-sheet-step')) || 0);
    return;
  }
  if (!event.target.closest('[data-meas-sheet-check]')) return;
  const btn = rowCheck(st.id);
  if (btn && !btn.disabled) btn.click();
}

function closeByEscape(event: KeyboardEvent): void {
  if (event.key !== 'Escape' || !st.id || viewerOpen()) return;
  if (document.querySelector('.offcanvas.show, .modal.show')) return;
  close(false);
}

/** 뒤로 가기에 크게 본 사진만 닫고, 방금 지나온 아래 창의 기록은 다시 만든다. */
function closePhotoOnly(): void {
  closeBigPhoto();
  try {
    window.history.pushState(stateWith(st.id), '');
  } catch (error) {
    console.warn('방문 기록을 남기지 못했습니다.', error);
    st.pushed = false;
  }
}

function goBack(event: PopStateEvent): void {
  const id = sheetIn(event.state);
  if (st.expectPop) {
    st.expectPop = false;
    unkeep();
  } else if (!st.id) {
    // 앞으로 가기로 아래 창의 기록에 다시 들어왔다.
    if (id && show(id)) st.pushed = true;
  } else if (viewerOpen()) {
    closePhotoOnly();
  } else if (id) {
    show(id, false);
  } else {
    close(true);
    unkeep();
  }
}

/** 창을 연 채 다른 화면으로 가면 머리와 메뉴가 막힌 채 남으므로 풀어 준다. */
function leave(): void {
  if (!st.id) return;
  st.id = null;
  document.documentElement.classList.remove(OPEN_CLASS);
  freeBehind();
}

/** 열린 채 새로 읽었으면 그 주문을, 주소에 focus_order 가 있으면 그 주문을 연다. */
function openFirst(restored: boolean): void {
  const kept = sheetIn(window.history.state);
  if (kept) {
    if (show(kept)) st.pushed = true;
    else unkeep();
  }
  const focus = readQuery('focus_order');
  // 실측 완료를 누르고 돌아왔으면 그 줄이 보이는 것으로 충분하다.
  if (st.id || restored || !/^\d+$/.test(focus) || !rowOf(focus)) return;
  dropFocusParam();
  reveal(focus, { flash: true });
  open(focus);
}

export function startSheet(leaving: AbortSignal, restored: boolean): void {
  document.addEventListener('click', press, { signal: leaving });
  document.addEventListener('foms:meas-glance:visit', (event) => {
    const { orderId } = (event as CustomEvent<{ orderId: string | null }>).detail;
    if (st.id && orderId === st.id) syncCheck();
  }, { signal: leaving });
  // 크게 본 사진도 Esc 로 닫힌다. 그쪽보다 먼저 받아야 사진이 열려 있었는지 알 수 있다.
  document.addEventListener('keydown', closeByEscape, { capture: true, signal: leaving });
  window.addEventListener('popstate', goBack, { signal: leaving });
  leaving.addEventListener('abort', leave);
  if (document.querySelector('[data-meas-glance]')) openFirst(restored);
}
