/** 휴대폰 목록의 담당자 탭. 고른 담당자의 묶음만 보인다. */
import { listen } from '../../shell/listen';
import { changeQuery } from './address';
import { groupsOf, nameOf, setOpen, syncCtl, syncToggle } from './groups';

interface SelectOptions {
  /** 옆으로 밀어서 바꿀 때 목록이 들어오는 쪽. */
  dir?: number;
  noUrl?: boolean;
  noScroll?: boolean;
}

function tabsOf(sec: Element): HTMLElement[] {
  return [...sec.querySelectorAll<HTMLElement>('[data-meas-glance-tab]')];
}

function tabName(tab: Element): string {
  return tab.getAttribute('data-meas-glance-tab') || '';
}

function writeUrl(name: string): void {
  changeQuery((params) => {
    if (name) params.set('mgr', name);
    else params.delete('mgr');
  });
}

/** 앞 탭의 끝이 조금 보이게 남겨, 왼쪽에 탭이 더 있는 것을 알린다. */
function revealTabInStrip(strip: Element, tab: HTMLElement): void {
  strip.scrollLeft = Math.max(0, tab.offsetLeft - 16 - (tab.previousElementSibling ? 56 : 0));
}

/** 탭이 머리 밑에 붙은 상태에서 탭을 바꾸면 목록 맨 위(탭 바로 밑)로 올린다. */
function scrollListTop(sec: Element): void {
  const strip = sec.querySelector<HTMLElement>('[data-meas-glance-tabs]');
  const panel = sec.querySelector('[data-meas-glance-list]');
  if (!strip || !panel) return;
  const want = strip.getBoundingClientRect().top + strip.offsetHeight;
  const top = panel.getBoundingClientRect().top;
  if (top < want - 1) window.scrollTo(0, window.scrollY + top - want);
}

function markTab(sec: Element, target: Element): void {
  tabsOf(sec).forEach((tab) => {
    tab.setAttribute('aria-selected', tab === target ? 'true' : 'false');
    tab.setAttribute('tabindex', tab === target ? '0' : '-1');
  });
  if (target.id) sec.querySelector('[data-meas-glance-list]')?.setAttribute('aria-labelledby', target.id);
}

function showGroups(sec: Element, name: string): void {
  groupsOf(sec).forEach((g) => {
    g.hidden = name !== '' && nameOf(g) !== name;
    g.classList.toggle('is-solo', name !== '');
    syncToggle(g);
  });
  const ctl = sec.querySelector<HTMLElement>('[data-meas-glance-ctl]');
  if (ctl) ctl.hidden = name !== '';
}

function slide(sec: Element, dir: number): void {
  const panel = sec.querySelector<HTMLElement>('[data-meas-glance-list]');
  if (!panel) return;
  panel.classList.remove('is-slide-l', 'is-slide-r');
  // 너비를 읽어야 브라우저가 앞 움직임을 끝낸 것으로 치고 다시 움직인다.
  void panel.offsetWidth;
  panel.classList.add(dir > 0 ? 'is-slide-l' : 'is-slide-r');
}

/** 그 이름의 탭이 없으면 false. 이름이 비면 '전체' 탭이다. */
export function selectTab(sec: Element, name: string, { dir = 0, noUrl = false, noScroll = false }: SelectOptions = {}): boolean {
  const target = tabsOf(sec).find((tab) => tabName(tab) === name);
  if (!target) return false;
  markTab(sec, target);
  showGroups(sec, name);
  const strip = sec.querySelector('[data-meas-glance-tabs]');
  if (strip) revealTabInStrip(strip, target);
  if (!noUrl) writeUrl(name);
  if (!noScroll) scrollListTop(sec);
  if (dir) slide(sec, dir);
  return true;
}

/** 지금 탭의 앞(-1)이나 뒤(1) 탭으로 옮긴다. */
export function goTab(sec: Element, dir: number): void {
  const tabs = tabsOf(sec);
  const next = tabs[tabs.findIndex((tab) => tab.getAttribute('aria-selected') === 'true') + dir];
  if (next) selectTab(sec, tabName(next), { dir });
}

function toggleGroup(sec: Element, grp: Element | null): void {
  if (!grp || grp.classList.contains('is-solo')) return;
  setOpen(grp, grp.classList.contains('is-closed'));
  syncCtl(sec);
}

function press(event: MouseEvent): void {
  if (!(event.target instanceof Element)) return;
  const sec = event.target.closest('[data-meas-glance]');
  if (!sec) return;
  const tab = event.target.closest('[data-meas-glance-tab]');
  if (tab) {
    selectTab(sec, tabName(tab));
    return;
  }
  const tog = event.target.closest('[data-meas-glance-tog]');
  if (tog) {
    toggleGroup(sec, tog.closest('[data-meas-glance-grp]'));
    return;
  }
  const all = event.target.closest('[data-meas-glance-all]');
  if (!all) return;
  const open = all.getAttribute('data-meas-glance-all') === 'open';
  groupsOf(sec).forEach((g) => setOpen(g, open));
  syncCtl(sec);
}

function moveByKey(event: KeyboardEvent): void {
  if (!(event.target instanceof Element)) return;
  const tab = event.target.closest<HTMLElement>('[data-meas-glance-tab]');
  const sec = tab?.closest('[data-meas-glance]');
  if (!tab || !sec) return;
  const tabs = tabsOf(sec);
  const now = tabs.indexOf(tab);
  const places: Partial<Record<string, number>> = {
    ArrowRight: (now + 1) % tabs.length,
    ArrowLeft: (now - 1 + tabs.length) % tabs.length,
    Home: 0,
    End: tabs.length - 1,
  };
  const next = tabs[places[event.key] ?? -1];
  if (!next) return;
  event.preventDefault();
  selectTab(sec, tabName(next));
  next.focus();
}

export function startTabs(leaving: AbortSignal): void {
  listen(leaving, document, 'click', press);
  listen(leaving, document, 'keydown', moveByKey);
}
