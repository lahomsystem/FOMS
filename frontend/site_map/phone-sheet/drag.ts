/** 휴대폰 아래 창을 끌어 높이 바꾸기. */
import {
  DRAG_THRESHOLD,
  FLICK_VELOCITY,
  HALF_RATIO,
  PEEK_PX,
  SNAPS,
  SNAP_KEY,
  type Snap,
  header,
  isSnap,
  listContent,
  mobileOn,
  panel,
} from './state';

interface Drag {
  id: number;
  startY: number;
  lastY: number;
  lastT: number;
  /** 1밀리초에 움직인 거리(px). 위로 가면 0 보다 작다. */
  velocity: number;
  /** 끌기 시작할 때 창의 자리. */
  base: number;
  /** 창을 잡았는지. 목록에서 시작하면 아래로 끄는 것이 확실해질 때까지 false 다. */
  active: boolean;
}

export let snap: Snap = 'half';
let drag: Drag | null = null;
/** 끌고 난 뒤 따라오는 클릭 한 번을 버린다. */
let suppressClick = false;

function sheetHeight(): number {
  return panel.offsetHeight || 0;
}

/** 그 높이일 때 창을 아래로 내린 거리(px). map-mobile.css 의 calc 와 같은 식이다. */
function snapY(name: Snap): number {
  const h = sheetHeight();
  if (name === 'full') return 0;
  if (name === 'half') return Math.max(0, h - Math.round(window.innerHeight * HALF_RATIO));
  return Math.max(0, h - PEEK_PX);
}

function nearestSnap(y: number): Snap {
  let best: Snap = 'peek';
  let bestDist = Infinity;
  for (const name of SNAPS) {
    const d = Math.abs(y - snapY(name));
    if (d < bestDist) { bestDist = d; best = name; }
  }
  return best;
}

/** 창을 그 높이로 옮긴다. `persist` 가 false 면 다음에 열 때 쓸 높이로 적어 두지 않는다. */
export function setSnap(name: Snap | undefined, persist = true): void {
  if (!isSnap(name)) return;
  snap = name;
  panel.classList.remove('fmm-dragging');
  panel.style.removeProperty('--fmm-drag-y');
  for (const each of SNAPS) {
    panel.classList.toggle('fmm-snap-' + each, each === name);
  }
  header.setAttribute('aria-expanded', name === 'peek' ? 'false' : 'true');
  if (!persist) return;
  try {
    window.localStorage.setItem(SNAP_KEY, name);
  } catch (err) {
    console.debug('[map-mobile] 스냅 저장 불가(프라이빗 모드 등)', err);
  }
}

export function storedSnap(): Snap {
  let saved = null;
  try {
    saved = window.localStorage.getItem(SNAP_KEY);
  } catch (err) {
    console.debug('[map-mobile] 스냅 복원 불가', err);
  }
  return isSnap(saved) ? saved : 'half';
}

function cycleSnap(): void {
  setSnap(snap === 'peek' ? 'half' : (snap === 'half' ? 'full' : 'peek'));
}

function dragStart(e: PointerEvent, fromContent: boolean): void {
  if (!mobileOn || drag) return;
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  drag = {
    id: e.pointerId,
    startY: e.clientY,
    lastY: e.clientY,
    lastT: Date.now(),
    velocity: 0,
    base: snapY(snap),
    active: !fromContent
  };
}

function dragMove(e: PointerEvent): void {
  if (!drag || e.pointerId !== drag.id) return;
  const dy = e.clientY - drag.startY;
  if (!drag.active) {
    // 목록에서 시작했으면 목록이 맨 위에 있고 아래로 끌 때만 창을 잡는다.
    if (dy > DRAG_THRESHOLD && listContent.scrollTop <= 0) drag.active = true;
    else if (Math.abs(dy) > DRAG_THRESHOLD) { drag = null; return; }
    else return;
  }
  const now = Date.now();
  if (now > drag.lastT) drag.velocity = (e.clientY - drag.lastY) / (now - drag.lastT);
  drag.lastY = e.clientY;
  drag.lastT = now;
  const y = Math.min(snapY('peek'), Math.max(0, drag.base + dy));
  panel.classList.add('fmm-dragging');
  panel.style.setProperty('--fmm-drag-y', y + 'px');
  if (e.cancelable) e.preventDefault();
}

function dragEnd(e: PointerEvent): void {
  if (!drag || e.pointerId !== drag.id) return;
  const moved = Math.abs(drag.lastY - drag.startY);
  const wasActive = drag.active && moved > 0;
  const velocity = drag.velocity;
  const y = drag.base + (drag.lastY - drag.startY);
  drag = null;
  if (!wasActive) return;
  suppressClick = moved > 6;
  if (Math.abs(velocity) > FLICK_VELOCITY) {
    const idx = SNAPS.indexOf(snap);
    setSnap(velocity < 0
      ? SNAPS[Math.min(SNAPS.length - 1, idx + 1)]
      : SNAPS[Math.max(0, idx - 1)]);
    return;
  }
  setSnap(nearestSnap(y));
}

/** 머리글과 목록을 끌거나, 머리글을 눌러 높이를 바꾸게 한다. */
export function startDrag(leaving: AbortSignal): void {
  header.addEventListener('pointerdown', (e) => { dragStart(e, false); }, { signal: leaving });
  listContent.addEventListener('pointerdown', (e) => { dragStart(e, true); }, { signal: leaving });
  document.addEventListener('pointermove', dragMove, { passive: false, signal: leaving });
  document.addEventListener('pointerup', dragEnd, { signal: leaving });
  document.addEventListener('pointercancel', dragEnd, { signal: leaving });

  header.addEventListener('click', () => {
    if (!mobileOn) return;
    if (suppressClick) { suppressClick = false; return; }
    cycleSnap();
  }, { signal: leaving });
  header.addEventListener('keydown', (e) => {
    if (!mobileOn) return;
    if (e.key !== 'Enter' && e.key !== ' ' && e.key !== 'Spacebar') return;
    e.preventDefault();
    cycleSnap();
  }, { signal: leaving });
}
