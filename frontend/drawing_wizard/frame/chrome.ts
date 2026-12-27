/** 떠 있는 막대 놓기, 알림이 떠 있을 시간, 머리 줄의 '도구' 메뉴. */

/** 화면 좌표의 네모. */
export interface Bounds { left: number; top: number; right: number; bottom: number }
/** 막대가 따라붙는 것(고른 그림 · 글)의 자리. */
interface Anchor { left: number; top: number; bottom: number }
/** 도면을 덮을 수 있는 칸. 닫혀 있거나 없으면 덮지 않은 것으로 본다. */
type Covers = readonly (HTMLElement | null | undefined)[] | null | undefined;

const EDGE = 8; // 막대와 보이는 캔버스 가장자리 사이(px)
const MIN_BAR_W = 160; // 막대 폭을 이보다 좁게 접지는 않는다

/** 알림이 떠 있을 시간(ms) — 최소 4초, 25자를 넘으면 한 글자에 0.08초씩 더, 최대 12초. */
export function toastMs(msg: unknown): number {
  const n = String(msg == null ? '' : msg).length;
  return Math.max(4000, Math.min(12000, 2000 + n * 80));
}

/** 보이는 사각형 — base 에서, 왼쪽 끝을 덮는 것(드로어)과 오른쪽 끝을 덮는 것(계산 칸)만큼 줄인다.
    가운데만 덮는 것은 무시한다. 모든 사각형은 화면 좌표 {left, top, right, bottom}. */
export function shrinkBounds(base: Bounds, covers?: readonly (Bounds | null)[] | null): Bounds {
  const b = { left: base.left, top: base.top, right: base.right, bottom: base.bottom };
  (covers || []).forEach(function (c) {
    if (!c || c.right - c.left <= 0 || c.bottom - c.top <= 0) { return; }
    if (c.right <= b.left || c.left >= b.right || c.bottom <= b.top || c.top >= b.bottom) { return; }   // 안 겹친다
    if (c.left <= b.left) { b.left = Math.min(b.right, c.right); }          // 왼쪽을 덮는다(제품 드로어)
    else if (c.right >= b.right) { b.right = Math.max(b.left, c.left); }    // 오른쪽을 덮는다(계산 칸)
  });
  return b;
}

/** 막대 왼쪽 위 자리. 그림 위(회전 손잡이 여유 lift 만큼 더 위)를 먼저 보고, 모자라면 그림 아래,
    둘 다 모자라면 보이는 칸 안으로 당긴다. 가로는 보이는 칸 왼쪽~오른쪽 안(가장자리 8px)에 둔다.
    anchor {left, top, bottom} · bar {w, h} · bounds {left, top, right, bottom} → {left, top} */
export function placeBar(anchor: Anchor, bar: { w: number; h: number }, bounds: Bounds, lift?: number): { left: number; top: number } {
  const minL = bounds.left + EDGE, maxL = bounds.right - bar.w - EDGE;
  const left = Math.max(minL, Math.min(anchor.left, maxL));
  const minT = bounds.top + EDGE, maxT = bounds.bottom - bar.h - EDGE;
  const above = anchor.top - bar.h - EDGE - (lift || 0);
  const below = anchor.bottom + EDGE;
  let top: number;
  if (above >= minT && above <= maxT) { top = above; }
  else if (below >= minT && below <= maxT) { top = below; }
  else { top = Math.max(minT, Math.min(above, maxT)); }
  return { left: Math.round(left), top: Math.round(top) };
}

function rectOf(el: HTMLElement | null | undefined): Bounds | null {
  if (!el || el.hidden) { return null; }
  const r = el.getBoundingClientRect();
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
}

/** 캔버스 칸의 그림 보이는 안쪽(스크롤 막대 뺌) 화면 사각형. */
function innerRectOf(el: HTMLElement | null): Bounds | null {
  const r = rectOf(el);
  if (!el || !r) { return null; }
  const left = r.left + (el.clientLeft || 0), top = r.top + (el.clientTop || 0);
  return { left: left, top: top, right: left + (el.clientWidth || r.right - r.left), bottom: top + (el.clientHeight || r.bottom - r.top) };
}

/** 보이는 캔버스(화면 좌표) — 캔버스 칸(스크롤 막대 뺌)을 창 안으로 자르고, 열린 계산 칸·드로어가 덮은 몫을 뺀다. */
export function visibleCanvas(canvas: HTMLElement | null, covers?: Covers): Bounds {
  const vw = window.innerWidth, vh = window.innerHeight;
  const seen = innerRectOf(canvas) || { left: 0, top: 0, right: vw, bottom: vh };
  const base = { left: Math.max(0, seen.left), top: Math.max(0, seen.top), right: Math.min(vw, seen.right), bottom: Math.min(vh, seen.bottom) };
  return shrinkBounds(base, (covers || []).map(rectOf));
}

/** 떠 있는 막대 하나를 보이는 캔버스 안에 놓는다. 폭 상한을 먼저 걸어 모자라면 두 줄로 접힌 뒤 크기를 잰다. */
export function placeFloating(el: HTMLElement | null, anchor: Anchor, lift: number, canvas: HTMLElement | null, covers?: Covers): void {
  if (!el) { return; }
  const b = visibleCanvas(canvas, covers);
  el.style.maxWidth = Math.max(MIN_BAR_W, Math.floor(b.right - b.left - EDGE * 2)) + 'px';
  el.style.left = Math.round(b.left) + 'px';   // 재기 전에 왼쪽 끝으로 — 화면 오른쪽 끝에 둔 채 재면 폭이 눌린 채로 잰다
  const pos = placeBar(anchor, { w: el.offsetWidth, h: el.offsetHeight }, b, lift);
  el.style.left = pos.left + 'px';
  el.style.top = pos.top + 'px';
}

/** 캔버스 크기가 바뀌거나(계산 칸 열고 닫기·제품 목록 접기) 덮는 칸이 열리고 닫히면 fn 을 다시 부른다. */
export function watchLayout(fn: () => void, canvas: HTMLElement | null, covers?: Covers): void {
  if (canvas && window.ResizeObserver) { new window.ResizeObserver(function () { fn(); }).observe(canvas); }
  if (!window.MutationObserver) { return; }
  (covers || []).forEach(function (el) {
    if (el) { new window.MutationObserver(function () { fn(); }).observe(el, { attributes: true, attributeFilter: ['hidden'] }); }
  });
}

function eachItem(menu: HTMLElement, fn: (item: HTMLButtonElement) => void): void {
  menu.querySelectorAll<HTMLButtonElement>('[data-tools-for]').forEach(fn);
}

function targetOf(item: HTMLElement): HTMLButtonElement | null { return document.getElementById(item.getAttribute('data-tools-for')!) as HTMLButtonElement | null; }

/** 메뉴를 열기 전에 항목을 원래 단추 상태에 맞춘다 — 없거나 숨은 단추의 항목은 숨기고, 잠긴 단추의 항목은 잠그고,
    계산 칸처럼 여닫는 단추는 지금 열렸는지(aria-expanded)를 항목의 aria-pressed 로 옮긴다. */
export function syncToolsMenu(menu: HTMLElement): void {
  eachItem(menu, function (item) {
    const target = targetOf(item);
    item.hidden = !target || !!target.hidden;
    item.disabled = !!target && (!!target.disabled || target.classList.contains('dws-disabled'));
    const open = target ? target.getAttribute('aria-expanded') : null;
    if (open != null) { item.setAttribute('aria-pressed', open === 'true' ? 'true' : 'false'); }
  });
}

/** 앱바 '도구 ▾' 연결. opts: { toggleMenu(menu), closeMenus() } — 마법사의 메뉴 열고 닫기를 그대로 쓴다. */
export function initToolsMenu(opts: { toggleMenu(menu: HTMLElement): void; closeMenus(): void }): boolean {
  const btn = document.getElementById('dws-btn-tools');
  const menu = document.getElementById('dws-tools-menu');
  if (!btn || !menu) { return false; }
  btn.addEventListener('click', function (e) {
    e.stopPropagation();   // 다른 앱바 메뉴처럼 — 문서 클릭 닫기와 겹치지 않게
    if (menu.hidden) { syncToolsMenu(menu); }
    opts.toggleMenu(menu);
    btn.setAttribute('aria-expanded', String(!menu.hidden));
  });
  eachItem(menu, function (item) {
    item.addEventListener('click', function () {
      opts.closeMenus();
      btn.setAttribute('aria-expanded', 'false');
      btn.focus();   // 닫힌 메뉴에 초점이 남지 않게(대화 상자를 여는 단추는 그쪽이 초점을 가져간다)
      const target = targetOf(item);
      if (target && !target.disabled) { target.click(); }   // 원래 단추의 처리(잠금·계산 칸 aria-expanded 포함)를 그대로
    });
  });
  if (window.MutationObserver) {   // 바깥 클릭·다른 메뉴로 닫혀도 aria-expanded 를 맞춘다
    new window.MutationObserver(function () { btn.setAttribute('aria-expanded', String(!menu.hidden)); })
      .observe(menu, { attributes: true, attributeFilter: ['hidden'] });
  }
  return true;
}
