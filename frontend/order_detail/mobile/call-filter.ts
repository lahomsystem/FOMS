/** 통화 결과로 목록을 거른다. */

const NO_ANSWER = 'no_answer';

function scopeOf(el) {
  return (el.closest && el.closest('[data-foms-lastcall-scope]')) || null;
}

function applyFilter(scope, on) {
  if (!scope) {
    return;
  }
  const cards = scope.querySelectorAll('[data-foms-last-call]');
  Array.prototype.forEach.call(cards, function (card) {
    card.hidden = on && card.getAttribute('data-foms-last-call') !== NO_ANSWER;
  });
  const hint = scope.querySelector('[data-foms-lastcall-hint]');
  if (hint) {
    hint.hidden = !on;
  }
}

function setChip(chip, on) {
  chip.classList.toggle('is-active', on);
  chip.setAttribute('aria-pressed', on ? 'true' : 'false');
}

export function startCallFilter(): void {
  if (window.__FOMS_CALL_FILTER_BOUND) {
    return;
  }
  window.__FOMS_CALL_FILTER_BOUND = true;

  document.addEventListener('click', function (ev) {
    if (!ev.target || !ev.target.closest) {
      return;
    }

    var chip = ev.target.closest('[data-foms-lastcall-filter]');
    if (chip) {
      ev.preventDefault();
      var willActivate = chip.getAttribute('aria-pressed') !== 'true';
      setChip(chip, willActivate);
      applyFilter(scopeOf(chip), willActivate);
      return;
    }

    // 형제 칩(필터 아님) 클릭 → 현재 스코프의 활성 필터 해제(단일 선택 정합).
    var sibling = ev.target.closest('.foms-v2h-chip');
    if (sibling && !sibling.hasAttribute('data-foms-lastcall-filter')) {
      var scope = scopeOf(sibling);
      var active = scope && scope.querySelector('[data-foms-lastcall-filter][aria-pressed="true"]');
      if (active) {
        setChip(active, false);
        applyFilter(scope, false);
      }
    }
  });
}
