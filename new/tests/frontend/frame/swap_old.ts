/** 옛 셸에서 화면을 갈아 끼우는 함수만 꺼내, 새 코드에 같은 일을 시킨 것과 견준다. */
import { vi } from 'vitest';
import oldText from '../../../static/js/runtime/erp-shell.js?raw';
import { page, put, same, type Note, type Page, type Pair } from './head_old_and_new';

/** 옛 파일이 숨겨 둔 것을 새 코드와 같은 이름으로 꺼낸다. */
const OPEN = `window.__old = { ensureExecutedScriptRegistry, activateScripts, teardownOpenOverlays, disposeBootstrapInstances,
  applyFragmentToMain, noteRenderedStillCurrent, syncRenderedUrl, shouldKeepOnPop, preloadFragmentStylesheets, warmFragmentStylesheets,
  lastRenderedKey: () => lastRenderedKey };`;

export interface Desk {
  /** 옛 셸이나 새 셸의 함수들. */
  shell: Page;
  main: HTMLElement;
  note: Note;
}

/** 시험이 정하는 시각. */
export const clock = { now: 0 };
let shell: Page = {};

function takeOld(): void {
  const text = oldText.replace(/\r\n/g, '\n');
  const end = text.lastIndexOf('})();');
  new Function(text.slice(0, end) + OPEN + text.slice(end))();
  shell = page.__old;
}

async function takeNew(): Promise<void> {
  shell = Object.assign({}, await import('../../../frontend/frame/shell/scripts'), await import('../../../frontend/frame/shell/overlays'),
    await import('../../../frontend/frame/shell/bootstrap-cleanup'), await import('../../../frontend/frame/shell/swap'),
    await import('../../../frontend/frame/shell/stylesheets'));
}

const pair: Pair = {
  old: takeOld,
  now: takeNew,
  names: ['__old', 'FOMS_ERP_SHELL', 'bootstrap', 'htmx'],
  prepare: (note) => {
    clock.now = 1_000_000;
    // 가짜 문서가 script 와 link 를 진짜로 받으러 가지 않고, 받은 것으로 친다.
    Object.assign((window as unknown as { happyDOM: { settings: object } }).happyDOM.settings,
      { disableJavaScriptFileLoading: true, disableCSSFileLoading: true, handleDisabledFileLoadingAsSuccess: true });
    vi.spyOn(Date, 'now').mockImplementation(() => clock.now);
    // 읽는 중인 문서에서는 옛 셸이 다른 화면을 미리 받지 않아, 시험이 시킨 일만 남는다.
    put(document, 'readyState', () => 'loading');
    put(window, 'setInterval', () => () => 0);
    window.history.replaceState(null, '', '/erp/as?b=2&a=1');
    document.body.removeAttribute('class');
    document.body.removeAttribute('style');
    document.body.innerHTML = '<main id="main-content"></main>';
    for (const name of ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped', 'foms:shell-fragment-checked']) {
      document.addEventListener(name, (event) => note(name, (event as CustomEvent).detail));
    }
  },
};

/** `before` 는 셸을 싣기 전에 문서를 차린다. 새것이 적은 것을 돌려준다. */
export function sameSwap(scene: (desk: Desk) => Promise<void> | void, before?: () => void): Promise<unknown[][]> {
  return same(pair, ({ note }) => scene({ shell, note, main: document.getElementById('main-content')! }), before);
}

/** 넘어간 약속의 뒷일이 모두 돌게 한다. */
export const settle = (): Promise<unknown> => vi.advanceTimersByTimeAsync(0);
