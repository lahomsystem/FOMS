/** 넓으면 주문 옆에 붙이고 좁으면 서랍으로 연다. 주문 화면은 창보다 좁게도 뜨므로 화면이 아니라 주문 틀의 너비를 잰다. */

const DOCK_MIN_SHELL_WIDTH = 1400;

let sizeWatcher: ResizeObserver | null = null;

/** 계산기를 옆에 펴면 자리가 없어 서랍으로 바꾼다. */
export function applyLayout(): void {
  const shell = document.getElementById('erpEditShell');
  const pane = document.getElementById('erpNaverDockPane');
  const opener = document.getElementById('erpNaverDockFab');
  if (!shell || !pane || !opener || !document.getElementById('erpNaverDockDrawer')) return;
  const docked = !shell.classList.contains('is-wdc-split-open') && shell.clientWidth >= DOCK_MIN_SHELL_WIDTH;
  pane.classList.toggle('d-none', !docked);
  shell.classList.toggle('is-naver-dock-open', docked);
  opener.classList.toggle('d-none', docked);
  if (docked) closeDrawer();
}

function setDrawer(open: boolean): void {
  const drawer = document.getElementById('erpNaverDockDrawer');
  if (!drawer) return;
  drawer.classList.toggle('is-open', open);
  drawer.setAttribute('aria-hidden', String(!open));
  document.getElementById('erpNaverDockFab')?.setAttribute('aria-expanded', String(open));
}

export function openDrawer(): void {
  setDrawer(true);
}

export function closeDrawer(): void {
  setDrawer(false);
}

/** 주문 틀의 너비가 바뀌거나 계산기를 펴고 접을 때마다 자리를 다시 정한다. */
export function watchLayout(): void {
  const shell = document.getElementById('erpEditShell');
  if (!shell || typeof ResizeObserver === 'undefined') return;
  sizeWatcher?.disconnect();
  sizeWatcher = new ResizeObserver(applyLayout);
  sizeWatcher.observe(shell);
  new MutationObserver(applyLayout).observe(shell, { attributes: true, attributeFilter: ['class'] });
}
