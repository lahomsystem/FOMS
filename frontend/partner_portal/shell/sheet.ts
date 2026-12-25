/** 휴대폰에서 아래에서 올라오는 창을 여닫는다. */
import { ask, offer } from '../../shell/hub';

// 틀이 연 창을 따로 묶인 화면 스크립트가 닫기도 한다. 초점을 돌려줄 단추를 모듈 변수에 두면 서로 못 보므로 함께 보는 자리에 둔다.
// 협력사 화면은 늘 문서를 통째로 새로 열어서, 단추를 붙들고 있어도 떠난 화면에 남지 않는다.
const OPENER = 'FomsPartnerSheetOpener';

const targetOf = (ev: Event): Element => ev.target as Element;

export function openSheet(sheet: HTMLElement, trigger: HTMLElement | null = null): void {
  offer(OPENER, trigger);
  sheet.hidden = false;
  document.body.classList.add('pp-sheet-open');
  sheet.querySelector<HTMLElement>('button, a, input, textarea')?.focus();
}

export function closeSheet(sheet: HTMLElement): void {
  sheet.hidden = true;
  document.body.classList.remove('pp-sheet-open');
  ask<HTMLElement>(OPENER)?.focus();
  offer(OPENER, null);
}

function onSheetClick(ev: Event): void {
  const trigger = targetOf(ev).closest<HTMLElement>('[data-pp-sheet-open]');
  if (trigger) {
    const sheet = document.getElementById(trigger.getAttribute('data-pp-sheet-open')!);
    if (sheet) openSheet(sheet, trigger);
    return;
  }
  const sheet = targetOf(ev).closest('[data-pp-sheet-close]')?.closest<HTMLElement>('[data-pp-sheet]');
  if (sheet) closeSheet(sheet);
}

function onEscape(ev: KeyboardEvent): void {
  if (ev.key !== 'Escape') return;
  const sheet = document.querySelector<HTMLElement>('[data-pp-sheet]:not([hidden])');
  if (sheet) closeSheet(sheet);
}

/** PC 에서는 늘 펼친 칸이고 휴대폰에서만 아래 창이 되는 자리. 그래서 `hidden` 대신 `is-open` 을 쓴다. 고른 장수를 제목 옆에 적는다. */
export function setSheet(sheet: Element | null | undefined, on: boolean): void {
  if (!sheet) return;
  sheet.classList.toggle('is-open', on);
  const picks = document.querySelector(`[data-pp-msheet-picks="${sheet.id}"]`);
  const count = sheet.querySelector('[data-pp-msheet-count]');
  if (!picks || !count) return;
  const picked = picks.querySelectorAll('input[type="checkbox"]:checked').length;
  count.textContent = picked ? `완공 사진 ${picked}장` : '';
}

function onSlidingClick(ev: Event): void {
  const trigger = targetOf(ev).closest('[data-pp-msheet-open]');
  if (trigger) setSheet(document.getElementById(trigger.getAttribute('data-pp-msheet-open')!), true);
  setSheet(targetOf(ev).closest('[data-pp-msheet-close]')?.closest('[data-pp-msheet]'), false);
}

/** 사진을 고르면 그 사진으로 할 일을 적는 창이 올라온다. */
function onPick(ev: Event): void {
  const picks = targetOf(ev).closest('[data-pp-msheet-picks]');
  if (picks) setSheet(document.getElementById(picks.getAttribute('data-pp-msheet-picks')!), true);
}

/** 틀에서 한 번만 부른다. 화면 스크립트가 이 파일을 들여와도 단추가 두 번 듣지 않게 따로 둔다. */
export function bindSheets(): void {
  document.addEventListener('click', onSheetClick);
  document.addEventListener('keydown', onEscape);
  document.addEventListener('click', onSlidingClick);
  document.addEventListener('change', onPick);
}
