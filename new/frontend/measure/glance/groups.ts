/** 휴대폰 목록의 담당자 묶음을 접고 편다. */

export function section(): HTMLElement | null {
  return document.querySelector('[data-meas-glance]');
}

export function groupsOf(sec: Element): HTMLElement[] {
  return [...sec.querySelectorAll<HTMLElement>('[data-meas-glance-grp]')];
}

export function nameOf(grp: Element): string {
  return grp.getAttribute('data-meas-glance-grp') || '';
}

function openNames(sec: Element): Set<string> {
  return new Set(groupsOf(sec).filter((g) => !g.classList.contains('is-closed')).map(nameOf));
}

/** 한 담당자 탭에서는 그 묶음이 늘 펼쳐져 있어 접는 단추를 쓰지 않는다. */
export function syncToggle(grp: Element): void {
  const tog = grp.querySelector('[data-meas-glance-tog]');
  if (!tog) return;
  const solo = grp.classList.contains('is-solo');
  tog.setAttribute('aria-expanded', solo || !grp.classList.contains('is-closed') ? 'true' : 'false');
  if (solo) tog.setAttribute('aria-disabled', 'true');
  else tog.removeAttribute('aria-disabled');
}

export function setOpen(grp: Element, open: boolean): void {
  grp.classList.toggle('is-closed', !open);
  syncToggle(grp);
}

/** 목록 위의 '펼침' 숫자와 '모두 펼치기 · 모두 접기' 단추를 지금 모습에 맞춘다. */
export function syncCtl(sec: Element): void {
  const ctl = sec.querySelector('[data-meas-glance-ctl]');
  if (!ctl) return;
  const openCount = sec.querySelector('[data-meas-glance-open-count]');
  if (openCount) openCount.textContent = String(openNames(sec).size);
  const anyClosed = groupsOf(sec).some((g) => g.classList.contains('is-closed'));
  ctl.querySelector('[data-meas-glance-all]')?.setAttribute('data-meas-glance-all', anyClosed ? 'open' : 'close');
  const label = ctl.querySelector('[data-meas-glance-all-label]');
  if (label) label.textContent = anyClosed ? '모두 펼치기' : '모두 접기';
}
