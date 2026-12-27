/** 생산 첫 화면의 모든 탭이 함께 쓰는 누르기와 머리 줄. */

import { shell } from '../../shell/bridges/shell';
import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { T } from '../lib/words';
import { write } from '../lib/write';
import { selectView, startSearch, toggleAllGroups, toggleGroup } from './home-list';
import { sayFailed } from './home-page';
import { startReceived } from './home-received';
import { finishStep, openLastStep, selectStep } from './home-step';

const NO_SHELL = 'data-foms-erp-no-shell';

/** 날짜 띠는 머리 줄 바로 아래에 붙는다. 머리 줄이 두 줄이 되어도 겹치지 않게 높이를 알려 준다. */
function watchBar(): void {
  const bar = root.querySelector<HTMLElement>('.foms-prod-home__bar');
  if (!bar) return;
  const tellHeight = (): void => root.style.setProperty('--fph-bar-h', `${bar.offsetHeight}px`);
  tellHeight();
  const observer = new ResizeObserver(tellHeight);
  observer.observe(bar);
  window.addEventListener('resize', tellHeight);
  stopWhenRemoved(root, [() => observer.disconnect(), () => window.removeEventListener('resize', tellHeight)]);
}

/** 줄 안에서 나머지 바뀐 것을 펼치고 접는다. 줄이 작업 시트로 가는 링크라 이동은 막는다. */
function toggleMore(button: HTMLElement, event: Event): void {
  event.preventDefault();
  const list = button.closest('[data-foms-home-dayrow], [data-foms-home-qrow]')?.querySelector<HTMLElement>('[data-foms-home-more-list]');
  if (!list) return;
  const open = attr(button, 'aria-expanded') !== 'true';
  button.setAttribute('aria-expanded', String(open));
  list.hidden = !open;
}

/** 셸이 있으면 본문만 새로 받아 바꿔 끼운다. 없으면 `false` 이고 링크가 화면을 옮긴다. */
function reloadByShell(link: HTMLAnchorElement, event: Event): boolean {
  const app = shell();
  if (!app?.navigateByShell || !app.isShellFragmentSwapUrl(link.href)) return false;
  event.preventDefault();
  void app.navigateByShell(link.href, { bypassCache: true, replaceHistory: true });
  return true;
}

/** 이동은 링크가 한다. 새 화면이 오기 전에 누른 탭부터 켠다. */
function lightTab(tab: Element): void {
  if (tab.hasAttribute(NO_SHELL)) return;
  for (const other of tab.parentElement?.children ?? []) {
    if (other.hasAttribute(NO_SHELL)) continue;
    other.classList.toggle('is-on', other === tab);
    if (other === tab) other.setAttribute('aria-current', 'page');
    else other.removeAttribute('aria-current');
  }
}

/** 누른 자리에서 할 일. `false` 를 돌려주면 다음 것도 살펴본다. */
type Act = (found: HTMLElement, event: Event) => unknown;

const ACTS: readonly [selector: string, act: Act][] = [
  ['[data-foms-home-more]', toggleMore],
  ['[data-foms-home-tog]', toggleGroup],
  ['[data-foms-home-all]', toggleAllGroups],
  ['[data-foms-home-view]', selectView],
  ['[data-foms-home-reload]', (found, event) => reloadByShell(found as HTMLAnchorElement, event)],
  ['.foms-prod-home__navtab, .pp-part', (found) => { lightTab(found); return false; }],
  ['[data-foms-home-steptab]', (found) => selectStep(attr(found, 'data-foms-home-steptab'))],
  ['[data-foms-home-step-done]', (found) => finishStep(found as HTMLButtonElement)],
];

function onClick(event: Event): void {
  for (const [selector, act] of ACTS) {
    const found = (event.target as Element).closest<HTMLElement>(selector);
    if (found && act(found, event) !== false) return;
  }
}

/** 내 계정의 언어를 저장하고 화면을 다시 받는다. */
async function onLanguage(event: Event): Promise<void> {
  const button = (event.target as Element).closest<HTMLButtonElement>('[data-foms-prod-lang-set] [data-lang]');
  if (!button || button.disabled || attr(button, 'aria-pressed') === 'true') return;
  button.disabled = true;
  const result = await write(String(button.parentElement?.getAttribute('data-url')), { lang: attr(button, 'data-lang') });
  if (result.ok) {
    window.location.reload();
    return;
  }
  button.disabled = false;
  sayFailed(result, T('처리하지 못했어요'));
}

export function startHomeActions(): void {
  startSearch();
  watchBar();
  openLastStep();
  root.addEventListener('click', onClick);
  root.addEventListener('click', (event) => { void onLanguage(event); });
  startReceived();
  // 주소에 적힌 주문의 줄이 화면 밖에 있으면 보이는 자리로 굴린다.
  root.querySelector('.fph-al.is-focus, [data-foms-defect].is-focus')?.scrollIntoView({ block: 'center' });
}
