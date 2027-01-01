import { describe, expect, it } from 'vitest';
import { startFolds } from '../../../frontend/split_install/folds';
import { only, same } from './phone-screen';
import type { Screen } from './phone-screen';

const tab = (key: string, on: boolean): string => `<a role="tab" class="fld-detail__tab${on ? ' fld-detail__tab--active' : ''}" data-fld-tab-key="${key}" aria-selected="${on}"><i>${key}</i></a>`;
const panel = (key: string, inside: string): string => `<section data-fld-panel="${key}"${key === 'drawing' ? '' : ' hidden'}>${inside}</section>`;
const thumb = (i: number, src: string, more = ''): string => `<button type="button" id="t${i}" data-fld-thumb="${i}" data-fld-src="${src}" ${more} aria-pressed="false"><img alt=""></button>`;
const DRAWINGS = `<a data-fld-drawing-stage data-fld-index="0" href="/a.png"><img data-fld-drawing-img src="/a.png" alt="가"><span data-fld-drawing-count>1 / 3</span></a>
  ${thumb(0, '/a.png', 'data-fld-title="가"')}${thumb(1, '/b.pdf', 'data-fld-pic="/pdf.svg" data-fld-title="나"')}${thumb(2, '/c.png')}
  <div data-fld-gallery hidden><span data-foms-erp-attachment-view-url="/a.png"></span><span id="c" data-foms-erp-attachment-view-url="/c.png"></span></div>`;
const EVIDENCE = `<b data-fld-photos="7" data-fld-photos-need="3">0/3장</b><b data-fld-photos="7" data-fld-photos-format="{n}장 올림 · {left}장 남음 · {need}장">-</b><b data-fld-photos="8">그대로</b>
  <b data-fld-signed="7" data-fld-signed-yes="받았습니다" data-fld-signed-no="받기 전">-</b><b data-fld-signed="7">-</b><small data-fld-left="7" data-fld-photos-need="2">-</small>`;
const html = `<article data-fld-detail data-fld-tab="drawing"><nav role="tablist">${tab('drawing', true)}${tab('info', false)}${tab('done', false)}</nav>
  ${panel('drawing', DRAWINGS)}${panel('info', '홍길동')}${panel('done', EVIDENCE)}</article>`;

const key = ({ find }: Screen, selector: string, name: string): boolean => find(selector).dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }));
const evidence = (detail: unknown): boolean => document.dispatchEvent(new CustomEvent('foms:cgate-evidence', { detail }));

describe('현장 상세의 탭', () => {
  it('누른 탭을 열고 주소를 맞추되 뒤로 가기 줄은 늘리지 않는다', async () => {
    const length = window.history.length;
    const searches: string[] = [];
    await same({ html }, async ({ press, look, did }) => {
      for (const name of ['info', 'done', 'done', 'drawing']) {
        const event = await press(`[data-fld-tab-key="${name}"] i`);
        did.push(['막음', event.defaultPrevented, window.location.search]);
        searches.push(window.location.search);
        look(name);
      }
    });
    expect(searches.slice(4)).toEqual(['?focus_order=7&tab=info', '?focus_order=7&tab=done', '?focus_order=7&tab=done', '?focus_order=7&tab=drawing']);
    expect(window.history.length).toBe(length);
  });

  it('화살표로 옆 탭을 열고 끝에서 돈다. 다른 키는 그대로 둔다', async () => {
    const did = await same({ html }, (screen) => {
      for (const [from, name] of [['drawing', 'ArrowLeft'], ['done', 'ArrowRight'], ['drawing', 'ArrowRight'], ['info', 'Enter']] as const) {
        const free = key(screen, `[data-fld-tab-key="${from}"]`, name);
        screen.did.push(['키', free, screen.find('article').getAttribute('data-fld-tab')]);
        screen.look(name);
      }
    });
    expect(only(did, '키')).toEqual([[false, 'done'], [false, 'drawing'], [false, 'info'], [true, 'info']]);
  });

  it('새 창으로 열려고 누르거나 이미 다른 스크립트가 맡은 누름은 건드리지 않는다', async () => {
    const did = await same({ html }, ({ find, did: log }) => {
      for (const init of [{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { altKey: true }, { button: 1 }]) {
        const event = new MouseEvent('click', { bubbles: true, cancelable: true, ...init });
        find('[data-fld-tab-key="info"]').dispatchEvent(event);
        log.push(['탭', find('article').getAttribute('data-fld-tab')]);
      }
      const taken = new MouseEvent('click', { bubbles: true, cancelable: true });
      find('nav').addEventListener('click', (event) => event.preventDefault());
      find('[data-fld-tab-key="info"]').dispatchEvent(taken);
      log.push(['탭', find('article').getAttribute('data-fld-tab')]);
    });
    expect(only(did, '탭')).toEqual(Array.from({ length: 6 }, () => ['drawing']));
  });
});

describe('현장 상세의 도면', () => {
  it('작은 그림을 누르면 큰 도면과 순번이 바뀐다', async () => {
    const did = await same({ html }, async ({ press, look, find, did: log }) => {
      for (const id of ['#t1 img', '#t2', '#t0']) {
        await press(id);
        const image = find<HTMLImageElement>('[data-fld-drawing-img]');
        log.push(['도면', image.getAttribute('src'), image.alt, find('[data-fld-drawing-count]').textContent]);
        look(id);
      }
    });
    expect(only(did, '도면')).toEqual([['/pdf.svg', '나', '2 / 3'], ['/c.png', '도면', '3 / 3'], ['/a.png', '가', '1 / 3']]);
  });

  it('큰 도면을 누르면 같은 도면을 크게 보기로 열고, PDF 는 링크로 둔다', async () => {
    const scripts = { fomsMountErpAttachmentPreviewGalleries: (root: HTMLElement) => {
      Object.assign(root.querySelector('[data-fld-gallery]') ?? {}, { _fomsErpAttachmentPreviewGalleryBound: true });
    } };
    const did = await same({ html, scripts }, async ({ press, find, did: log }) => {
      find('#c').addEventListener('click', () => { log.push(['크게 보기', 'c']); });
      await press('#t2');
      log.push(['막음', (await press('[data-fld-drawing-img]')).defaultPrevented]);
      await press('#t1');
      log.push(['막음', (await press('[data-fld-drawing-img]')).defaultPrevented]);
    });
    expect(only(did, '크게 보기')).toEqual([['c']]);
    expect(only(did, '막음')).toEqual([[true], [false]]);
  });

  it('크게 보기 스크립트가 없으면 링크 그대로 연다', async () => {
    const did = await same({ html }, async ({ press, did: log }) => {
      log.push(['막음', (await press('[data-fld-drawing-stage]')).defaultPrevented]);
    });
    expect(only(did, '막음')).toEqual([[false]]);
  });
});

describe('분할시공의 도면', () => {
  const stage = (total: number): string => `<a data-fld-drawing-stage data-fld-index="0" href="/a.png"><img data-fld-drawing-img src="/a.png" alt="가"><span data-fld-drawing-count>1 / ${total}</span></a>`;
  const more = '<button type="button" data-spl-more="box" data-spl-open="1차 도면 2장 보기" data-spl-close="1차 도면 접기">1차 도면 2장 보기</button>';
  const picture = (name: string, id: string): string => `<span id="${id}" data-foms-erp-attachment-view-url="/${name}.png"></span>`;
  const galleries = `<div data-fld-gallery hidden>${picture('a', 'all-a')}${picture('b', 'all-b')}</div><div data-fld-gallery="round" hidden>${picture('a', 'round-a')}</div>`;
  const one = `<article data-fld-detail>${stage(1)}<div id="box" data-fld-rounds hidden>${thumb(0, '/a.png')}${thumb(1, '/b.png', 'data-fld-other')}${thumb(2, '/c.png', 'data-fld-other')}</div>${more}${galleries}</article>`;
  const two = `<article data-fld-detail>${stage(2)}<div>${thumb(0, '/a.png')}${thumb(1, '/b.png')}<div id="box" data-fld-rounds hidden>${thumb(2, '/c.png', 'data-fld-other')}</div></div>${more}</article>`;
  startFolds();

  it('펴면 장수를 모두 세고, 접으면 이번 차수의 첫 도면으로 돌아간다', async () => {
    const did = await same({ html: one }, async ({ press, find, did: log }) => {
      const note = (): void => { log.push(['도면', find('[data-fld-drawing-count]').textContent, find('[data-fld-drawing-stage]').getAttribute('href'), find('#box').hidden]); };
      await press('[data-spl-more]');
      note();
      await press('#t2');
      note();
      await press('[data-spl-more]');
      note();
    });
    expect(only(did, '도면')).toEqual([['1 / 3', '/a.png', false], ['3 / 3', '/c.png', false], ['1 / 1', '/a.png', true]]);
  });

  it('이번 차수 도면이 여러 장이면 접은 채로도 골라 보고, 펴도 고른 도면이 그대로다', async () => {
    const did = await same({ html: two }, async ({ press, find, did: log }) => {
      for (const selector of ['#t1', '[data-spl-more]']) {
        await press(selector);
        log.push(['도면', find('[data-fld-drawing-count]').textContent, find('[data-fld-drawing-stage]').getAttribute('href')]);
      }
    });
    expect(only(did, '도면')).toEqual([['2 / 2', '/b.png'], ['2 / 3', '/b.png']]);
  });

  it('접었을 때는 이번 차수만, 폈을 때는 모두 크게 넘겨 본다', async () => {
    const scripts = { fomsMountErpAttachmentPreviewGalleries: (root: HTMLElement) => {
      for (const box of root.querySelectorAll('[data-fld-gallery]')) Object.assign(box, { _fomsErpAttachmentPreviewGalleryBound: true });
    } };
    const did = await same({ html: one, scripts }, async ({ press, find, did: log }) => {
      for (const id of ['all-a', 'round-a']) find(`#${id}`).addEventListener('click', () => { log.push(['크게 보기', id]); });
      await press('[data-fld-drawing-img]');
      await press('[data-spl-more]');
      await press('[data-fld-drawing-img]');
    });
    expect(only(did, '크게 보기')).toEqual([['round-a'], ['all-a']]);
  });
});

describe('사진과 서명 글', () => {
  it.each([
    [{ orderId: 7, afterCount: 1, signed: false }, '남은 일: 시공 후 사진 1장 · 고객 서명'],
    [{ orderId: '7', afterCount: '2', signed: true }, '완료할 준비가 끝났습니다.'],
    [{ orderId: 7, afterCount: 5, signed: false }, '남은 일: 고객 서명'],
    [{ orderId: 7, afterCount: -3, signed: true }, '남은 일: 시공 후 사진 2장'],
    [{ orderId: 7 }, '남은 일: 시공 후 사진 2장 · 고객 서명'],
    [{ orderId: '', afterCount: 2 }, '-'], [{ orderId: null }, '-'], [null, '-'],
  ])('완료 창이 %j 를 알리면 같은 주문의 글만 고친다', async (detail, text) => {
    const did = await same({ html }, ({ find, did: log }) => {
      evidence(detail);
      log.push(['남은 일', find('[data-fld-left]').textContent]);
    });
    expect(only(did, '남은 일')).toEqual([[text]]);
  });

  it('화면을 갈아 끼운 뒤에는 새 화면의 글을 고친다', async () => {
    await same({ html }, async ({ comeBack }) => {
      await comeBack();
      evidence({ orderId: 7, afterCount: 3, signed: true });
    });
  });
});
