/** 받은 조각을 끼우고 그 안의 스크립트를 돌리는 일이 옛 셸과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { page } from './head_old_and_new';
import { clock, sameSwap, type Desk } from './swap_old';

/** 요소가 떠날 때 함께 사라지는 것까지 포함해, 브라우저가 script 를 어떻게 돌릴지 정하는 값. */
const scriptsIn = (box: Element): unknown[] => Array.from(box.querySelectorAll('script'), (script) =>
  [script.outerHTML, script.async, script.defer, script.type, script.nonce]);

const replaceChild = Node.prototype.replaceChild;

/** 다시 만들어 끼운 script 만 돈다. 조각에 적힌 것을 그대로 둔 것은 돌지 않는다. */
function watchRun(note: Desk['note']): void {
  vi.spyOn(Node.prototype, 'replaceChild').mockImplementation(function replace(this: Node, fresh: Node, old: Node) {
    note('돈다', (fresh as Element).outerHTML);
    return replaceChild.call(this, fresh, old) as never;
  });
}

const PIECE = `<p>목록</p>
  <script src="/a.js" defer></script>
  <script type="module" src="/dist/b.js"></script>
  <script data-foms-run-once type="module" src="/dist/shared.js?v=1"></script>
  <script data-foms-run-once src="/old-shared.js" defer></script>
  <script data-foms-run-once="early">1</script>
  <script data-foms-run-once>2</script>
  <script id="c" src="https://cdn.example/c.js" async nonce="n1" crossorigin="anonymous" integrity="sha384-x"></script>
  <script id="data" type="application/json">{"a": 1}</script>
  <div><script type="module">3</script><script async>4</script></div>`;

test('조각의 script 는 옛것과 같은 값으로 다시 만들고, 한 번만 돌릴 것은 건너뛴다', async () => {
  const log = await sameSwap(({ shell, main, note }) => {
    watchRun(note);
    for (const url of ['/erp/as', '/erp/dashboard']) {
      note(shell.applyFragmentToMain(PIECE, url), scriptsIn(main));
    }
  }, () => { document.head.innerHTML = '<script src="/old-shared.js" defer></script>'; });
  const ran = log.filter(([what]) => what === '돈다').map(([, tag]) => String(tag));
  expect(ran.filter((tag) => tag.includes('/dist/b.js'))).toHaveLength(2);
  expect(ran.filter((tag) => tag.includes('/dist/shared.js'))).toHaveLength(1);
  expect(ran.filter((tag) => tag.includes('/old-shared.js'))).toHaveLength(0);
  expect(ran.filter((tag) => tag.includes('"early"'))).toHaveLength(1);
});

test('module 과 defer 는 async 를 꺼서 적힌 차례대로 돌게 한다', async () => {
  await sameSwap(({ shell, main }) => {
    shell.applyFragmentToMain(PIECE, '/erp/as');
    const waits = Array.from(main.querySelectorAll('script[src]'), (script) => (script as HTMLScriptElement).async);
    expect(waits).toEqual([false, false, false, false, true]);
  });
});

test('받지 못한 공용 script 는 다음에 갈아 끼울 때 다시 받는다', async () => {
  const log = await sameSwap(({ shell, main, note }) => {
    watchRun(note);
    const piece = '<script data-foms-run-once src="/x.js" defer></script><script data-foms-run-once src="/x.js" defer></script>';
    shell.applyFragmentToMain(piece, '/erp/as');
    shell.applyFragmentToMain(piece, '/erp/as');
    note('두 번째까지');
    shell.applyFragmentToMain('', '/erp/as');
    shell.applyFragmentToMain('<script data-foms-run-once src="/y.js" defer></script>', '/erp/as');
    main.querySelector('script')!.dispatchEvent(new Event('error'));
    shell.applyFragmentToMain('<script data-foms-run-once src="/y.js" defer></script>', '/erp/as');
  });
  expect(log.filter(([, tag]) => String(tag).includes('/y.js'))).toHaveLength(2);
});

test('적어 두기 전에 돌리면 한 번만 돌릴 것도 그대로 돌린다', async () => {
  await sameSwap(({ shell, main, note }) => {
    watchRun(note);
    main.innerHTML = PIECE;
    shell.activateScripts(main);
    shell.activateScripts(main);
    shell.ensureExecutedScriptRegistry();
    shell.ensureExecutedScriptRegistry();
    shell.activateScripts(main);
  });
});

test('치우기 · 끼우기 · 적기 · 돌리기 · htmx · 알리기 차례가 같다', async () => {
  const log = await sameSwap(({ shell, main, note }) => {
    const look = (what: string): void => note(what, main.getAttribute('data-foms-shell-checked-at'), main.innerHTML);
    const none = { getInstance: () => null };
    const seen = (name: string) => ({ getInstance: () => ({ dispose: () => look(`${name} 치움`) }) });
    page.bootstrap = { Modal: seen('Modal'), Offcanvas: none, Toast: seen('Toast'), Popover: seen('Popover') };
    page.htmx = { process: (element: Element) => { look(`htmx ${element.id}`); } };
    document.addEventListener('foms:main-content-swapped', () => look('알림'));
    watchRun(note);
    main.innerHTML = '<div class="modal show">옛것</div><script data-foms-run-once src="/once.js"></script>';
    note(shell.applyFragmentToMain('새것<script>1</script><script data-foms-run-once src="/once.js"></script>', '/erp/as?z=1&a=2', { etag: 'e1', checkedAt: 77 }));
    note(shell.lastRenderedKey());
  });
  expect(log.map(([what]) => what)).toEqual(['Modal 치움', 'Modal 치움', 'Toast 치움', 'Popover 치움', '돈다', 'htmx main-content',
    'foms:main-content-swapped', '알림', 'foms:erp-shell-fragment-swapped', true, '/erp/as?a=2&z=1']);
});

test('htmx 가 없거나 오류를 내도, 주소나 본문이 없어도 옛것과 같다', async () => {
  await sameSwap(({ shell, main, note }) => {
    for (const htmx of [undefined, {}, { process: () => { throw new TypeError('x'); } }]) {
      page.htmx = htmx;
      note(shell.applyFragmentToMain('<b>1</b>', '/erp/as', { etag: null }), main.outerHTML);
    }
    clock.now += 5;
    note(shell.applyFragmentToMain('<b>2</b>', ''), main.outerHTML, shell.lastRenderedKey());
    main.remove();
    note(shell.applyFragmentToMain('<b>3</b>', '/erp/dashboard'), shell.lastRenderedKey());
  });
});

test('다시 물어본 화면이 지금 그려진 것과 같을 때만 확인한 때를 새로 적는다', async () => {
  const log = await sameSwap(({ shell, main, note }) => {
    const check = (key: string, etag?: string | null): void => {
      clock.now += 10;
      shell.noteRenderedStillCurrent(key, etag);
      note(key, etag, main.getAttribute('data-foms-shell-checked-at'));
    };
    check('/erp/as?a=1&b=2', 'e1');
    shell.applyFragmentToMain('', '/erp/as', { etag: 'e1' });
    check('/erp/as', 'e1');
    check('/erp/as', 'e2');
    check('/erp/dashboard', 'e1');
    check('/erp/as', null);
    shell.applyFragmentToMain('', '/erp/as');
    check('/erp/as', null);
    check('/erp/as', 'e1');
    shell.applyFragmentToMain('', '/erp/as', { etag: 'e1' });
    main.remove();
    check('/erp/as', 'e1');
  });
  expect(log.filter(([what]) => what === 'foms:shell-fragment-checked')).toEqual([['foms:shell-fragment-checked', { key: '/erp/as' }]]);
});

test('뒤로 가기는 창이 쌓은 기록이고 그려진 화면이 지금 주소와 같을 때만 그대로 둔다', async () => {
  const log = await sameSwap(({ shell, note }) => {
    const ask = (): void => note(shell.lastRenderedKey(), ...[null, undefined, {}, { fomsShellKeep: 0 }, { fomsShellKeep: 1 }, 'x']
      .map((state) => shell.shouldKeepOnPop(state)));
    ask();
    window.history.replaceState(null, '', '/erp/as?mgr=3');
    ask();
    shell.syncRenderedUrl();
    ask();
    shell.applyFragmentToMain('', '/erp/dashboard');
    ask();
  });
  expect(log.filter((line) => line.length === 7).map((line) => line[5])).toEqual([true, false, true, false]);
});
