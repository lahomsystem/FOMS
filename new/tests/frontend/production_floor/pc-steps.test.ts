import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { Answer } from './browser';
import { find } from './home-scene';
import { click, ok, same, type Seen } from './home-screen';
import { actOf, BOX, CLOSE, editSwap, got, ONE } from './pc-scene';

const SHEET = '[data-foms-prod-sheet-page]';
const CUT = '[data-foms-pc-sheet="cut"]';
const LOG = '[data-foms-sheet-log]';
const LINK = '[data-foms-sheet-loglink]';
const HTML = readFileSync('tests/frontend/production_floor/pages/sheet-pc-7.html', 'utf8').replace(/\r\n/g, '\n');
const BUTTON = (why: string, hint: string): string => (
  `<button class="is-${why ? 'off' : 'on'}" data-foms-sheet-complete ${why ? `aria-disabled="true" data-foms-sheet-complete-why="${why}"` : ''}>완료<i data-foms-sheet-complete-hint ${hint}></i></button>`);

function edited(html: string, edit: (page: HTMLElement) => void): string {
  const page = new DOMParser().parseFromString(html, 'text/html');
  edit(page.querySelector(SHEET) as HTMLElement);
  return page.documentElement.outerHTML;
}

/** 저장한 뒤 서버가 새로 그린 작업 시트. */
const after = (edit: (page: HTMLElement) => void = () => undefined): string => edited(HTML, (page) => {
  (page.querySelector('[data-foms-sheet-steps-count]') as Element).textContent = '1/3';
  (page.querySelector(CUT) as Element).innerHTML = '<span>재단</span> ✓';
  page.querySelector(LOG)?.setAttribute('data-foms-sheet-log-keys', '{"keys":[]}');
  page.querySelector(LINK)?.closest('.foms-prod-page__box')?.setAttribute('data-foms-sheet-parts', '{"cut":1}');
  page.insertAdjacentHTML('beforeend', BUTTON('', 'hidden'));
  edit(page);
});

/** 작업 시트에서 창을 열어 한 장을 완료하고 닫는다. `page` 는 닫은 뒤 다시 받는 작업 시트다. */
function finish(page: Answer, now: (root: HTMLElement) => void = () => undefined): Promise<Seen> {
  return same({
    page: 'sheet-pc-7', url: '/erp/production/sheet/7', scripts: ['sheet-parts', 'pc-sheet', 'pc-sheet-write'], swap: editSwap,
    answers: [...got({ order_id: 7 }), ok({}), ...got({ order_id: 7 }), page],
    steps: [click(CUT), click(actOf(ONE)), click(CLOSE)],
    before: () => {
      const root = find(SHEET);
      find(BOX).setAttribute('data-edit', '1');
      root.insertAdjacentHTML('beforeend', BUTTON('재단 1장', ''));
      now(root);
    },
  });
}

const reloads = (seen: Seen): number => seen.log.filter(([kind]) => kind === 'reload').length;

describe('작업 시트에서 저장하고 닫으면', () => {
  it('공정 칸과 [제작 완료]를 서버가 가진 모습으로 바꾸고 초점을 되돌린다', async () => {
    const seen = await finish([200, after()], () => {
      find(LINK).insertAdjacentHTML('beforebegin', '<p data-foms-sheet-stepmsg>막혔어요</p>');
      find(LINK).setAttribute('aria-expanded', 'true');
      find(LOG).hidden = false;
      find(LOG).setAttribute('data-loaded', '1');
    });
    expect(seen.log[seen.log.length - 1]).toEqual(['fetch', 'https://foms.test/erp/production/sheet/7', { credentials: 'same-origin', headers: { Accept: 'text/html' } }]);
    expect(find('[data-foms-sheet-steps-count]').textContent).toBe('1/3');
    expect(find(CUT).textContent).toBe('재단 ✓');
    expect(document.activeElement).toBe(find(CUT));
    expect(find('[data-foms-sheet-stepmsg]').hidden).toBe(true);
    expect([find(LOG).hidden, find(LOG).hasAttribute('data-loaded'), find(LOG).getAttribute('data-foms-sheet-log-keys')]).toEqual([true, false, '{"keys":[]}']);
    expect(find(LINK).getAttribute('aria-expanded')).toBe('false');
    const button = find('[data-foms-sheet-complete]');
    expect([button.className, button.hasAttribute('aria-disabled'), find('[data-foms-sheet-complete-hint]').hidden]).toEqual(['is-on', false, true]);
    expect(reloads(seen)).toBe(0);
  });

  it('첫 도면을 완료한 주문에는 [바뀐 기록 보기]가 생긴다', async () => {
    await finish([200, after()], () => { find(LINK).remove(); find(LOG).remove(); });
    expect(find(LINK).nextElementSibling).toBe(find(LOG));
    expect(find(LOG).nextElementSibling).toBe(find('[data-foms-sheet-defect-recent]'));
  });

  it('기록도 [제작 완료]도 없는 시트는 공정 칸만 바꾼다', async () => {
    const seen = await finish([200, after((page) => page.querySelectorAll(`${LINK}, ${LOG}, [data-foms-sheet-complete]`).forEach((node) => node.remove()))], () => {
      find(LINK).remove();
      find(LOG).remove();
    });
    expect(find('[data-foms-sheet-steps-count]').textContent).toBe('1/3');
    expect(document.querySelector(LINK)).toBeNull();
    expect(reloads(seen)).toBe(0);
  });

  it.each<[string, Answer]>([
    ['제작 단계가 바뀌었으면', [200, after((page) => page.setAttribute('data-foms-prod-page-stage', 'DONE'))]],
    ['공정 상자가 없으면', [200, after((page) => page.querySelector(CUT)?.closest('.foms-prod-page__box')?.remove())]],
    ['공정 수가 없으면', [200, after((page) => page.querySelector('[data-foms-sheet-steps-count]')?.remove())]],
    ['작업 시트가 아니면', [200, '<p>로그인</p>']],
    ['거절하면', [500, '고장']],
    ['끊기면', 'cut'],
  ])('%s 화면을 통째로 다시 읽는다', async (_name, page) => {
    expect(reloads(await finish(page))).toBe(1);
  });
});
