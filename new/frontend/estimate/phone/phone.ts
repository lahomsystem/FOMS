/** 휴대폰 화면. 화면이 좁을 때 한 번 갈아입고, 넓어져도 되돌리지 않는다. */
import { startBaseCards } from './base-rows';
import { buildBottomBar, buildMaster, fillEditor, foldNotes } from './builder';
import { startCart } from './cart';
import { startModeSwitches } from './mode-switch';
import { buildHeader, buildSavedSheet } from './saved-sheet';
import { startSelectSheet } from './select-sheet';
import { useNumberKeys } from './small-parts';

function dress(): void {
  if (document.body.classList.contains('wd-builder')) return;
  document.body.classList.add('wd-calc-mobile', 'wd-builder');
  buildHeader();
  buildSavedSheet();
  buildMaster();
  buildBottomBar();
  fillEditor();
  foldNotes();
  startBaseCards();
  startModeSwitches();
  startSelectSheet();
  startCart();
  useNumberKeys(document);
}

export function startPhone(): void {
  const narrow = window.matchMedia('(max-width: 991.98px)');
  if (narrow.matches) dress();
  narrow.addEventListener('change', () => {
    if (narrow.matches) dress();
  });
}
