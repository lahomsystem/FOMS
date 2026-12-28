/** 화면을 갈아 끼우기 전에 열린 창과 화면 잠금을 치우는 일이 옛 셸과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { page } from './head_old_and_new';
import { sameSwap, type Desk } from './swap_old';

type Kind = 'modal' | 'offcanvas';
interface Trouble { hideFails?: boolean; disposeFails?: boolean; moving?: boolean }

const PARTS = ['Modal', 'Offcanvas', 'Collapse', 'Toast', 'Dropdown', 'Tooltip', 'Popover'];
const BACKDROPS = '<div class="modal-backdrop"></div><div class="offcanvas-backdrop"></div>';

/** 요소마다 무엇이 붙어 있는지 정해 두는 가짜 Bootstrap. 치운 것은 다시 나오지 않는다. */
class FakeBootstrap {
  private readonly made = new Map<string, object>();

  constructor(private readonly note: Desk['note']) {
    page.bootstrap = Object.fromEntries(PARTS.map((name) => [name, { getInstance: (element: Element) => this.made.get(name + element.id) ?? null }]));
  }

  put(name: string, id: string, { hideFails, disposeFails, moving }: Trouble = {}): void {
    this.made.set(name + id, {
      _isTransitioning: moving,
      hide: () => {
        this.note('닫음', name, id);
        if (hideFails) throw new TypeError('닫기');
      },
      dispose: () => {
        this.note('치움', name, id);
        this.made.delete(name + id);
        if (disposeFails) throw new TypeError('치우기');
      },
    });
  }
}

const lockBody = (): void => {
  document.body.className = 'modal-open keep';
  document.body.setAttribute('style', 'overflow: hidden; padding-right: 15px; color: red;');
  document.body.insertAdjacentHTML('beforeend', BACKDROPS);
};
const noteBody = (note: Desk['note']): void =>
  note(document.documentElement.className, document.body.className, document.body.style.cssText, document.querySelectorAll('[class$="backdrop"]').length);
const clean = ({ shell, main }: Desk): void => {
  shell.teardownOpenOverlays(main);
  shell.disposeBootstrapInstances(main);
};

test('닫혀 있는 것까지 붙어 있는 것은 모두 치운다', async () => {
  const log = await sameSwap((desk) => {
    const fake = new FakeBootstrap(desk.note);
    desk.main.innerHTML = `<div class="modal" id="m"></div><div class="offcanvas show" id="o"></div><div class="collapse" id="c"></div>
      <div class="collapsing" id="g"></div><div class="toast" id="t"></div><a data-bs-toggle="dropdown" id="d"></a>
      <a data-bs-original-title="" id="i"></a><a data-bs-toggle="modal" id="n"></a>`;
    for (const name of PARTS) for (const id of 'mocgtdin') fake.put(name, id, { disposeFails: id === 'i' || id === 'o' });
    lockBody();
    clean(desk);
    noteBody(desk.note);
  });
  expect(log.filter(([what]) => what === '치움')).toHaveLength(7 * PARTS.length);
});

test.each<[string, Kind, string, Trouble, string[]]>([
  ['여는 중이면 다 열린 뒤 닫고, 닫힌 뒤 치운다', 'offcanvas', 'showing', {}, ['shown', 'shown', 'hidden', 'hidden']],
  ['닫는 중이면 닫힌 뒤 치운다', 'offcanvas', 'hiding', {}, ['shown', 'hidden']],
  ['모달이 움직이는 중이면 닫힌 뒤 치운다', 'modal', '', { moving: true }, ['shown', 'hidden']],
  ['닫다가 오류가 나면 바로 치운다', 'modal', 'showing', { hideFails: true }, ['shown', 'hidden']],
  ['늦게 치우다 오류가 나도 넘어간다', 'offcanvas', 'hiding', { disposeFails: true }, ['hidden']],
  ['끝났다는 소식이 없으면 1초 뒤에 치운다', 'modal', 'hiding', {}, []],
])('%s', async (_name, kind, state, trouble, events) => {
  const part = kind === 'modal' ? 'Modal' : 'Offcanvas';
  const log = await sameSwap((desk) => {
    const fake = new FakeBootstrap(desk.note);
    desk.main.innerHTML = `<div class="${kind} show ${state}" id="w"></div>`;
    const element = desk.main.firstElementChild!;
    fake.put(part, 'w', trouble);
    fake.put('Tooltip', 'w');
    clean(desk);
    clean(desk);
    desk.main.innerHTML = '';
    lockBody();
    for (const event of events) {
      desk.note(event);
      element.dispatchEvent(new Event(`${event}.bs.${kind}`));
      noteBody(desk.note);
    }
    for (const ms of [999, 1, 5000]) {
      vi.advanceTimersByTime(ms);
      desk.note(ms);
      noteBody(desk.note);
    }
  });
  expect(log.filter(([what, name]) => what === '치움' && name === part)).toHaveLength(1);
});

test('새 화면에 열린 창이 있으면 1초 뒤에 치울 때 화면 잠금을 풀지 않는다', async () => {
  const log = await sameSwap((desk) => {
    new FakeBootstrap(desk.note).put('Modal', 'w', { moving: true });
    desk.main.innerHTML = '<div class="modal" id="w"></div>';
    clean(desk);
    desk.main.innerHTML = '<div class="offcanvas show"></div>';
    lockBody();
    vi.advanceTimersByTime(1000);
    noteBody(desk.note);
  });
  expect(log[log.length - 1]).toEqual(['', 'modal-open keep', expect.stringContaining('hidden'), 2]);
});

test('Bootstrap 이 없거나 일부만 있어도, 치울 곳이 없어도 옛것과 같다', async () => {
  await sameSwap((desk) => {
    const { shell, note } = desk;
    desk.main.innerHTML = '<div class="modal show" id="w"></div>';
    for (const bootstrap of [undefined, {}, { Modal: undefined, Tooltip: {} }]) {
      page.bootstrap = bootstrap;
      document.documentElement.className = 'fld-rm-lock';
      lockBody();
      shell.teardownOpenOverlays(null);
      shell.disposeBootstrapInstances(null);
      noteBody(note);
      clean(desk);
      noteBody(note);
      document.querySelectorAll('[class$="backdrop"]').forEach((backdrop) => backdrop.remove());
    }
  });
});

const LOCKS = 'foms-cgate-open fld-rm-lock x-opened -open open lock keep a_b-open modal-open';

test.each<[string, string, string, boolean]>([
  ['밖에 열린 창이 없다', '', '', true],
  ['본문 안의 창은 곧 사라진다', '<div role="dialog"></div>', '', true],
  ['밖에 열린 창', '', '<div role="dialog"></div>', false],
  ['밖에 열린 aria-modal 창', '', '<div aria-modal="true"></div>', false],
  ['밖에 열린 dialog', '', '<dialog open></dialog>', false],
  ['hidden 인 창', '', '<div role="dialog" hidden></div>', true],
  ['display: none 인 창', '', '<div role="dialog" style="display: none"></div>', true],
  ['visibility: hidden 인 창', '', '<div role="dialog" style="visibility: hidden"></div>', true],
  ['자리를 차지하지 않는 창', '', '<div role="dialog" class="no-box"></div>', true],
  ['닫힌 창 뒤에 열린 창', '', '<div role="dialog" hidden></div><div role="dialog"></div>', false],
])('화면 잠금 — %s', async (_name, inside, outside, freed) => {
  await sameSwap(({ shell, main, note }) => {
    new FakeBootstrap(note);
    vi.spyOn(Element.prototype, 'getClientRects').mockImplementation(function rects(this: Element) {
      return (this.classList.contains('no-box') ? [] : [{}]) as unknown as DOMRectList;
    });
    main.innerHTML = inside;
    document.body.insertAdjacentHTML('beforeend', outside);
    document.documentElement.className = LOCKS;
    document.body.className = LOCKS;
    shell.teardownOpenOverlays(main);
    noteBody(note);
    expect(document.body.classList.contains('fld-rm-lock')).toBe(!freed);
  });
});
