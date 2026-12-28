/** 검수 사진 크게 보기. 옛 파일과 새 코드에 같은 누름을 주고 화면을 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import openText from '../../../static/js/common/inspect-photo-open.js?raw';
import viewerText from '../../../static/js/common/inspect-photo-viewer.js?raw';
import { cleanFiles, compare, put, runOld, win } from './files_pair';

const load = async () => {
  await import('../../../frontend/frame/files/inspect-viewer');
  await import('../../../frontend/frame/files/inspect-open');
};
const OLD = `${viewerText}\n${openText}`;
const PHOTOS = [
  { url: '/a.jpg', mid: '/a-mid.jpg', by: '홍길동', at: '12-23 10:00', title: '<김철수> #1', sub: '도면 1/2 · 장' },
  { url: '/b.jpg', fresh: true },
  { mid: '/c-mid.jpg' },
];

let log: unknown[] = [];

function prepare() {
  log = [];
  vi.useFakeTimers();
  document.body.innerHTML = `<button id="opener">열기</button><div id="host"></div>
<div data-insp-photos='${JSON.stringify(PHOTOS).replace(/</g, '&lt;')}'><button data-insp-at="1"><img id="in" src="/t.jpg"></button><button data-insp-at="x" id="odd">?</button></div>
<div data-insp-photos="깨짐"><button data-insp-at="0" id="bad">?</button></div><div data-insp-photos="null"><button data-insp-at="0" id="nul">?</button></div>
<div data-insp-photos=""><button data-insp-at="0" id="none">?</button></div><button data-insp-at="0" id="lone">?</button>`;
  put(HTMLElement.prototype, 'scrollTo', function (this: HTMLElement, o: ScrollToOptions) {
    log.push(['scroll', o]);
    this.scrollLeft = o.left!;
  });
  const width = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'clientWidth');
  Object.defineProperty(HTMLElement.prototype, 'clientWidth', { configurable: true, get: () => 100 });
  return () => (width ? Object.defineProperty(HTMLElement.prototype, 'clientWidth', width) : Reflect.deleteProperty(HTMLElement.prototype, 'clientWidth'));
}

const find = <T extends Element = HTMLElement>(selector: string) => document.querySelector(selector) as unknown as T;
const press = (selector: string) => (find(selector) as HTMLElement).click();
const focused = () => (document.activeElement as HTMLElement | null)?.outerHTML.slice(0, 80);
const seen = () => structuredClone({
  log, html: document.body.innerHTML, focused: focused(), open: !!win.FomsInspectViewer.box(), box: win.FomsInspectViewer.box()?.className ?? null,
});

function key(name: string, shiftKey = false) {
  const event = new KeyboardEvent('keydown', { key: name, shiftKey, bubbles: true, cancelable: true });
  (document.activeElement ?? document.body).dispatchEvent(event);
  log.push(['key', name, event.defaultPrevented]);
}

async function same(act: (steps: unknown[]) => void) {
  const [before, after] = await compare(OLD, load, () => {
    const restore = prepare();
    const steps: unknown[] = [];
    act(steps);
    win.FomsInspectViewer.close(true);
    restore();
    return steps;
  });
  expect(after).toEqual(before);
  return after;
}

afterEach(cleanFiles);

describe('검수 사진 크게 보기', () => {
  it('열고 넘기고 키를 눌러도 화면이 같다', async () => {
    const after = await same((steps) => {
      win.FomsInspectViewer.open({ photos: PHOTOS, opener: find('#opener') });
      steps.push(seen());
      for (const selector of ['.insp-v__bot button:last-child', '.insp-v__bot button:last-child', '.insp-v__bot button:last-child', '.insp-v__bot button:first-child']) {
        press(selector);
        steps.push(seen());
      }
      for (const name of ['ArrowRight', 'ArrowLeft', 'ArrowLeft', 'ArrowLeft', 'a']) { key(name); steps.push(seen()); }
      press('.insp-v__roll img');
      press('.insp-v__roll img');
      find('.insp-v__roll div:nth-child(2) img').dispatchEvent(new MouseEvent('click'));
      find('.insp-v__roll div:nth-child(3) img').dispatchEvent(new MouseEvent('click'));
      steps.push(seen());
      find('.insp-v__roll').scrollLeft = 160;
      find('.insp-v__roll').dispatchEvent(new Event('scroll'));
      vi.advanceTimersByTime(119);
      steps.push(seen());
      vi.advanceTimersByTime(1);
      steps.push(seen());
      window.dispatchEvent(new Event('resize'));
      steps.push(seen());
      key('Escape');
      steps.push(seen());
      key('Escape');
      window.dispatchEvent(new Event('resize'));
      steps.push(seen());
    });
    expect(JSON.stringify(after)).toContain('아직 저장하지 않은 사진');
  });

  it('지우기 단추 · 초점 가두기 · 화면 잠금 · 영어 보기', async () => {
    const after = await same((steps) => {
      win.FomsProdLang = { raw: (node: Element) => node.setAttribute('translate', 'no') };
      let clicks = 0;
      document.body.addEventListener('click', () => { clicks += 1; });
      win.FomsInspectViewer.open({ photos: PHOTOS, at: 9, host: find('#host'), onDelete: (i: number) => log.push(['del', i]) });
      press('.insp-v__del');
      press('.insp-v__bot button:first-child');
      press('.insp-v__del');
      for (const shift of [false, true]) {
        find('.insp-v__del').focus(); key('Tab', shift); steps.push(seen());
        find('.insp-v__roll').focus(); key('Tab', shift); steps.push(seen());
        find('.insp-v__bot button:first-child').focus(); key('Tab', shift); steps.push(seen());
        find('#opener').focus(); key('Tab', shift); steps.push(seen());
      }
      win.FomsInspectViewer.box().inert = true;
      key('Escape');
      steps.push(seen(), clicks);
      win.FomsInspectViewer.box().inert = false;
      press('.insp-v__top > button:last-child');
      steps.push(seen());
      win.FomsInspectViewer.open({ photos: [] });
      win.FomsInspectViewer.open();
      steps.push(seen());
    });
    expect(JSON.stringify(after)).toContain('사진 지우기');
  });

  it.each(['#in', '#odd', '#bad', '#nul', '#none', '#lone', '#opener'])('%s 를 누르면 같은 화면이 된다', async (selector) => {
    await same((steps) => {
      press(selector);
      steps.push(seen());
      win.FomsInspectViewer.close();
      steps.push(seen());
    });
  });

  it('옛 파일과 겹쳐 실려도, 파일이 다시 돌아도 한 벌이다', async () => {
    cleanFiles();
    const restore = prepare();
    await load();
    const first = win.FomsInspectViewer;
    vi.resetModules();
    await load();
    runOld(OLD);
    expect(win.FomsInspectViewer).toBe(first);
    expect(win.__FOMS_INSPECT_OPEN_BOUND).toBe(true);
    const opened = vi.spyOn(first, 'open');
    press('#in');
    expect(opened).toHaveBeenCalledTimes(1);
    expect(Object.keys(first)).toEqual(['open', 'close', 'box']);
    first.close();
    restore();
  });
});
