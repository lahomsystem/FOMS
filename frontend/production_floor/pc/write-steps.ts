/** PC 로 연 작업 시트를 다시 받아 공정 칸과 [제작 완료] 단추를 서버가 가진 모습으로 바꾼다. */

const CELL = 'data-foms-pc-sheet';
const STAGE = 'data-foms-prod-page-stage';

/** 짜임이 달라 칸을 못 찾으면 던진다. 그러면 화면을 통째로 다시 읽는다. */
function need(node: Element, selector: string): HTMLElement {
  const found = node.querySelector<HTMLElement>(selector);
  if (!found) throw new Error(selector);
  return found;
}

/** 공정 칸을 묶은 상자. 상자 제목은 말에 따라 바뀌므로 칸으로 찾는다. */
function stepsBox(page: Element): Element {
  const found = (page.querySelector(`[${CELL}]`) ?? page).closest('.foms-prod-page__box');
  if (!found) throw new Error('steps box');
  return found;
}

function copyAttribute(to: Element, from: Element, name: string): void {
  const value = from.getAttribute(name);
  if (value === null) to.removeAttribute(name);
  else to.setAttribute(name, value);
}

function copySteps(box: Element, fresh: Element): void {
  const focused = document.activeElement?.getAttribute(CELL);
  const steps = need(box, '.foms-prod-page__steps');
  const copy = document.importNode(need(fresh, '.foms-prod-page__steps'), true);
  steps.textContent = '';
  steps.append(...Array.from(copy.childNodes));
  if (focused) box.querySelector<HTMLElement>(`[${CELL}="${focused}"]`)?.focus();
  need(box, '[data-foms-sheet-steps-count]').textContent = need(fresh, '[data-foms-sheet-steps-count]').textContent;
  const message = box.querySelector<HTMLElement>('[data-foms-sheet-stepmsg]');
  if (message) message.hidden = true;
}

/** 첫 도면을 완료한 주문에는 [바뀐 기록 보기]가 새로 생긴다. 있던 것은 닫아 두어 다음에 열 때 다시 받게 한다. */
function copyHistory(box: Element, fresh: Element): void {
  const link = box.querySelector('[data-foms-sheet-loglink]');
  const newLink = fresh.querySelector('[data-foms-sheet-loglink]');
  if (!link) {
    if (!newLink) return;
    const before = box.querySelector('[data-foms-sheet-defect-recent]');
    for (const node of [newLink, need(fresh, '[data-foms-sheet-log]')]) box.insertBefore(document.importNode(node, true), before);
    return;
  }
  link.setAttribute('aria-expanded', 'false');
  const list = box.querySelector<HTMLElement>('[data-foms-sheet-log]');
  if (!list) return;
  list.hidden = true;
  list.removeAttribute('data-loaded');
  const newList = fresh.querySelector('[data-foms-sheet-log]');
  if (newList) copyAttribute(list, newList, 'data-foms-sheet-log-keys');
}

function copyComplete(page: Element, fresh: Element): void {
  const button = page.querySelector('[data-foms-sheet-complete]');
  const newButton = fresh.querySelector('[data-foms-sheet-complete]');
  if (!button || !newButton) return;
  button.className = newButton.className;
  for (const name of ['aria-disabled', 'data-foms-sheet-complete-why']) copyAttribute(button, newButton, name);
  const hint = button.querySelector<HTMLElement>('[data-foms-sheet-complete-hint]');
  const newHint = newButton.querySelector<HTMLElement>('[data-foms-sheet-complete-hint]');
  if (hint && newHint) hint.hidden = newHint.hidden;
}

/** 다시 받지 못했거나 제작 단계가 바뀌었으면 화면을 통째로 다시 읽는다. */
export async function refreshSteps(page: HTMLElement): Promise<void> {
  try {
    const response = await fetch(window.location.href, { credentials: 'same-origin', headers: { Accept: 'text/html' } });
    const html = response.ok ? await response.text() : '';
    const fresh = need(new DOMParser().parseFromString(html, 'text/html').documentElement, '[data-foms-prod-sheet-page]');
    if (fresh.getAttribute(STAGE) !== page.getAttribute(STAGE)) throw new Error('stage');
    const box = stepsBox(page);
    const freshBox = stepsBox(fresh);
    copyAttribute(box, freshBox, 'data-foms-sheet-parts');
    copySteps(box, freshBox);
    copyHistory(box, freshBox);
    copyComplete(page, fresh);
  } catch {
    window.location.reload();
  }
}
