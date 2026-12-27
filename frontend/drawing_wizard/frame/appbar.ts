/** 머리 줄. 메뉴 자리 · Esc 로 메뉴 닫기 · 좁은 화면에서 도구 이름 접기. */

const EDGE = 8; // 메뉴와 화면 가장자리 사이(px)
const BAR_MENUS = ['dws-tools-menu', 'dws-preset-menu', 'dws-shape-menu', 'dws-export-menu'];
const ESC_MENUS = BAR_MENUS.concat(['dws-mt-preset-menu']); // Esc 는 편집 막대의 프리셋 메뉴도 닫는다
const OVER_MENU = 'dialog[open], #dws-help:not([hidden]), #dws-lightbox:not([hidden])'; // 이것이 떠 있으면 Esc 는 그쪽 몫
const NAME_STEPS = ['all', 'two', 'none']; // 이름 다 · 자주 쓰는 '선택'·'텍스트'만 · 그림만
const SUB_KEEP = 72; // 고객명은 이만큼(다섯 글자쯤)은 남긴다
const TITLE_MIN = 76; // 제목 칸 최소 폭(.dws-appbar-titlewrap 의 min-width 와 같다)
const HYST = 16; // 이름을 다시 펼 때는 이만큼(px) 더 남아야 편다

/** 메뉴를 여는 단추 — 메뉴와 같은 .dws-dropdown 안의 첫 단추. */
function menuToggle(menu: HTMLElement): HTMLButtonElement | null {
  const box = menu.parentElement;
  return box ? box.querySelector('button') : null;
}

/** fixed 메뉴의 왼쪽 자리 — 단추 왼쪽에 맞추고, 화면 밖으로 나갈 때만 오른쪽 끝(8px 안)으로 당긴다. */
export function menuLeft(btnLeft: number, menuW: number, vw: number): number {
  return Math.round(Math.max(EDGE, Math.min(btnLeft, vw - menuW - EDGE)));
}

/** 열린 메뉴를 그 단추 아래에 놓는다(fixed 일 때만 — 넓은 화면의 absolute 메뉴는 CSS 그대로).
    닫히거나 넓은 화면으로 바뀌면 손댄 자리를 지운다. */
export function placeMenu(menu: HTMLElement): void {
  menu.style.left = '';
  menu.style.right = '';
  const btn = menuToggle(menu);
  if (menu.hidden || !btn || window.getComputedStyle(menu).position !== 'fixed') { return; }
  menu.style.left = menuLeft(btn.getBoundingClientRect().left, menu.offsetWidth, window.innerWidth) + 'px';
  menu.style.right = 'auto';
}

function isTyping(el: Element | null): boolean {
  return !!(el && ((el as HTMLElement).isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)));
}

/** Esc — 열린 메뉴를 닫고 초점을 그 단추로 돌린다. 마법사의 Esc(그림 선택 풀기)까지 가지 않게 여기서 멈춘다.
    글 편집 중(편집 막대의 프리셋 메뉴)이면 초점은 편집 칸에 그대로 둔다. 메뉴를 닫았으면 true. */
export function closeMenuByEsc(e: KeyboardEvent, menus: readonly HTMLElement[], closeMenus: () => void): boolean {
  if (e.key !== 'Escape' && e.key !== 'Esc') { return false; }
  const open = menus.find(function (m) { return !m.hidden; });
  if (!open) { return false; }
  e.preventDefault();
  e.stopPropagation();
  const btn = menuToggle(open);
  const typing = isTyping(document.activeElement);
  closeMenus();
  if (btn && !typing) { btn.focus(); }
  return true;
}

/** 글 전체 폭 — 말줄임으로 잘렸으면 scrollWidth, 아니면 글자 범위(Range) 폭(칸 폭이 아니라 글 폭). */
function textWidth(el: Element | null): number {
  if (!el) { return 0; }
  const rg = document.createRange();
  rg.selectNodeContents(el);
  return Math.max(el.scrollWidth > el.clientWidth + 1 ? el.scrollWidth : 0, rg.getBoundingClientRect().width);
}

/** 오른쪽 묶음 앞에 남는 빈 자리(px) — 묶음은 오른쪽 끝에 붙으므로 처음 보이는 단추 왼쪽 끝 − 묶음 왼쪽 끝. */
function spareRoom(right: Element): number {
  const left = right.getBoundingClientRect().left;
  const first = Array.from(right.children, function (kid) { return kid.getBoundingClientRect(); }).find(function (r) { return r.width > 0; });
  return first ? first.left - left : 0;
}

/** 지금 앱바가 한 줄에 들어가는가 — 오른쪽 묶음이 앱바 밖으로 밀리지 않고, 주문 번호가 다 보이고, 고객명 몫이 남는다.
    margin 이 있으면 그만큼 더 남아야 한다(이름을 다시 펼 때의 여유) — 남는 몫 = 제목 칸이 더 줄 수 있는 폭(긴 고객명은
    다섯 글자 몫까지 줄어든다) + 오른쪽 묶음 앞 빈 자리. */
function appbarFits(bar: HTMLElement, margin: number): boolean {
  const wrap = bar.querySelector('.dws-appbar-titlewrap');
  const right = bar.querySelector('.dws-appbar-right');
  if (!wrap || !right) { return true; }
  const pad = parseFloat(window.getComputedStyle(bar).paddingRight) || 0;
  if (right.getBoundingClientRect().right > bar.getBoundingClientRect().right - pad + 1) { return false; }
  const need = Math.max(textWidth(bar.querySelector('.dws-appbar-title')),
    Math.min(textWidth(bar.querySelector('.dws-appbar-sub')), SUB_KEEP));
  const titleRoom = wrap.clientWidth + 0.5 - need;
  if (titleRoom < 0) { return false; }
  return !(margin > 0) || titleRoom + spareRoom(right) >= margin;
}

/** 제목 칸 상한 — [나가기] + 틈 + 주문 번호·고객명 중 긴 글 폭을 앱바 --dws-left-w 로 남긴다(앱바 격자의
    왼쪽 열 상한). 자리가 넉넉해도 제목 칸은 글 폭까지만 넓어지고 남는 자리는 도구 묶음 뒤로 가서, 오른쪽 묶음 폭이
    바뀌어도 가운데 도구 묶음이 따라 움직이지 않는다. 잰 폭(px)을 돌려준다(못 재면 0 — 속성을 건드리지 않는다). */
export function fitLeft(bar: HTMLElement): number {
  const left = bar.querySelector('.dws-appbar-left');
  const wrap = bar.querySelector('.dws-appbar-titlewrap');
  if (!left || !wrap) { return 0; }
  const text = Math.max(textWidth(bar.querySelector('.dws-appbar-title')), textWidth(bar.querySelector('.dws-appbar-sub')));
  const w = Math.ceil(wrap.getBoundingClientRect().left - left.getBoundingClientRect().left + Math.max(text, TITLE_MIN) + 1);
  bar.style.setProperty('--dws-left-w', w + 'px');
  return w;
}

/** 도구 이름을 보일 만큼만 — 다 → '선택'·'텍스트'만 → 그림만 순서로 대 보고 처음 맞는 것을 앱바 data-seg-names 로
    남긴다. 지금보다 이름을 더 펴는 단계는 HYST 만큼 더 남아야 고른다(접는 쪽은 바로 — 단추가 화면 밖으로 밀리면 안 된다).
    옆으로 미는 줄(좁은 폭, grid 아님)은 그림만이라 속성을 지운다(CSS 폭 단계가 숨긴다). 고른 단계를 돌려준다. */
export function fitSegNames(bar: HTMLElement): string {
  if (window.getComputedStyle(bar).display !== 'grid') {
    bar.removeAttribute('data-seg-names');
    bar.style.removeProperty('--dws-left-w');
    return '';
  }
  fitLeft(bar);
  const now = NAME_STEPS.indexOf(bar.getAttribute('data-seg-names') || '');   // 지금 단계(-1 = 처음 재는 것)
  return NAME_STEPS.find(function (step, i) {
    bar.setAttribute('data-seg-names', step);
    return i === NAME_STEPS.length - 1 || appbarFits(bar, now >= 0 && i < now ? HYST : 0);
  }) || '';
}

function byIds(ids: string[]): HTMLElement[] {
  return ids.map(function (id) { return document.getElementById(id); }).filter(function (el) { return el !== null; });
}

/** 메뉴가 열리고 닫힐 때마다, 누가 열었든 자리를 잡고 지운다. */
function watchMenus(menus: HTMLElement[]): void {
  menus.forEach(function (m) {
    new MutationObserver(function () { placeMenu(m); }).observe(m, { attributes: true, attributeFilter: ['hidden'] });
  });
}

/** 머리 줄의 폭이 달라질 수 있을 때마다 `later` 를 부른다. */
function watchWidth(bar: HTMLElement, later: () => void): void {
  const right = bar.querySelector('.dws-appbar-right');   // 상태 글은 이 폭을 바꾸지 않는다
  if (right && window.ResizeObserver) { new window.ResizeObserver(later).observe(right); }
  const wrap = bar.querySelector('.dws-appbar-titlewrap');   // 도면을 불러온 뒤 고객명이 바뀌면 남길 몫도 바뀐다
  if (wrap) { new MutationObserver(later).observe(wrap, { childList: true, characterData: true, subtree: true }); }
  if (document.fonts && document.fonts.ready) { void document.fonts.ready.then(later); }
}

/** 머리 줄을 잇는다. `closeMenus` 는 마법사의 메뉴 닫기다. */
export function init({ closeMenus }: { closeMenus: () => void }): void {
  const bar = document.querySelector<HTMLElement>('.dws-appbar');
  const escMenus = byIds(ESC_MENUS), barMenus = byIds(BAR_MENUS);
  document.addEventListener('keydown', function (e) {   // 잡는 단계(capture)라 마법사의 Esc 처리보다 먼저 온다
    if ((e.key === 'Escape' || e.key === 'Esc') && !document.querySelector(OVER_MENU)) { closeMenuByEsc(e, escMenus, closeMenus); }
  }, true);
  watchMenus(barMenus);
  function placeOpen(): void { barMenus.forEach(function (m) { if (!m.hidden) { placeMenu(m); } }); }
  if (bar) { bar.addEventListener('scroll', placeOpen); }   // 줄을 옆으로 밀면 메뉴도 단추를 따라간다
  let queued = false;
  function later(): void {   // 다음에 그릴 때 한 번만 잰다. 크기가 바뀌었다는 알림 안에서 크기를 바꾸면 끝없이 맴돈다
    if (queued) { return; }
    queued = true;
    window.requestAnimationFrame(function () { queued = false; placeOpen(); if (bar) { fitSegNames(bar); } });
  }
  window.addEventListener('resize', later);
  if (!bar) { return; }
  fitSegNames(bar);
  watchWidth(bar, later);
}
