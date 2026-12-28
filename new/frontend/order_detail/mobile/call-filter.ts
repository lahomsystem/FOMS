/** 통화 결과로 목록을 거른다. */

declare global {
  interface Window {
    __FOMS_CALL_FILTER_BOUND?: boolean;
  }
}

const NO_ANSWER = 'no_answer';

function scopeOf(el: Element): Element | null {
  return (el.closest && el.closest('[data-foms-lastcall-scope]')) || null;
}

function applyFilter(scope: Element | null, on: boolean): void {
  if (!scope) {
    return;
  }
  const cards = scope.querySelectorAll<HTMLElement>('[data-foms-last-call]');
  Array.prototype.forEach.call(cards, function (card: HTMLElement) {
    card.hidden = on && card.getAttribute('data-foms-last-call') !== NO_ANSWER;
  });
  const hint = scope.querySelector<HTMLElement>('[data-foms-lastcall-hint]');
  if (hint) {
    hint.hidden = !on;
  }
}

function setChip(chip: Element, on: boolean): void {
  chip.classList.toggle('is-active', on);
  chip.setAttribute('aria-pressed', on ? 'true' : 'false');
}

/** 같은 줄의 다른 칩(전체 · 보류 · 재확인)을 누르면 켜 둔 거르기를 푼다. */
function releaseFilter(target: Element): void {
  const sibling = target.closest('.foms-v2h-chip');
  if (sibling && !sibling.hasAttribute('data-foms-lastcall-filter')) {
    const scope = scopeOf(sibling);
    const active = scope && scope.querySelector('[data-foms-lastcall-filter][aria-pressed="true"]');
    if (active) {
      setChip(active, false);
      applyFilter(scope, false);
    }
  }
}

function onClick(ev: Event): void {
  const target = ev.target;
  if (!(target instanceof Element)) {
    return;
  }
  const chip = target.closest('[data-foms-lastcall-filter]');
  if (chip) {
    ev.preventDefault();
    const willActivate = chip.getAttribute('aria-pressed') !== 'true';
    setChip(chip, willActivate);
    applyFilter(scopeOf(chip), willActivate);
    return;
  }
  releaseFilter(target);
}

export function startCallFilter(): void {
  if (window.__FOMS_CALL_FILTER_BOUND) {
    return;
  }
  window.__FOMS_CALL_FILTER_BOUND = true; // noqa: FOMS1 — 옛 스크립트도 이 이름을 보고 한 번만 묶는다
  document.addEventListener('click', onClick); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
}
