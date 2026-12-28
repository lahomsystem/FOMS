/** 휴대폰에서 주문을 지우고 되돌린다. */
import { openConfirm } from './confirm-sheet';
import { mount, qs, unmount } from './sheet';
import { renderUndoToastIfAny } from './undo';

function openMenu(root: Element): void {
  const host = mount('foms-mdel-menu-tpl');
  if (!host) { return; }
  const more = qs('[data-foms-more-open]');
  if (more) { more.setAttribute('aria-expanded', 'true'); }
  const blocked = root.getAttribute('data-guard-level') === 'blocked';
  const del = qs('[data-mdel-open-confirm]', host)!;
  const lock = qs<HTMLButtonElement>('[data-mdel-blocked]', host)!;
  if (blocked) {
    del.hidden = true;
    lock.hidden = false;
    lock.disabled = true;
  } else {
    del.addEventListener('click', function () { unmount(host); openConfirm(root); });
  }
}

function init(): void {
  renderUndoToastIfAny();
  const root = document.getElementById('foms-mobile-delete-root');
  if (!root) { return; }
  const more = qs('[data-foms-more-open]');
  if (!more) { return; }
  more.addEventListener('click', function () {
    if (qs('.foms-mdel-layer')) { return; }
    openMenu(root);
  });
}

export function startMobileDelete(): void {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  } else {
    init();
  }
}
