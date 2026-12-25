import { describe, expect, it, vi } from 'vitest';

import { board, card, row, table, workers } from './pieces';
import { cut, expectSame, page, type Stage } from './support';

const DETAIL = 'GET /erp/as/card-detail/7';
const html = (text: string) => () => new Response(text, { headers: { 'Content-Type': 'text/html' } });
const folded = board(card({ more: '<details class="erp-as-mobile-card__detail"><summary>자세히</summary><div data-as-card-lazy data-order-id="7"></div></details>' }));
const detail = `<div class="as-tl-item__body">문짝이 처졌음</div>${workers(7, '김철수')}<input type="date" class="editable-date-as" data-field="as_visit_date" value="2026-12-16">`;

const open = async ({ send }: Stage) => {
  document.querySelector('details')?.setAttribute('open', '');
  await send('details', new Event('toggle'));
};

describe('카드 펼치기', () => {
  it('펼치면 상세를 한 번만 받아 넣는다', async () => {
    const { log } = await expectSame({ html: folded, answers: { [DETAIL]: html(detail) } }, async (stage) => {
      await open(stage);
      stage.keep();
      await open(stage);
    });
    expect(log).toHaveLength(2);
  });

  it('받아 넣은 날짜 칸도 저장된다', async () => {
    const answers = { [DETAIL]: html(detail), 'POST /api/update_order_field': html('{"success": true}') };
    const { log } = await expectSame({ html: folded, answers }, async (stage) => {
      await open(stage);
      await stage.put('[data-as-card-lazy] .editable-date-as', '2026-12-22', 'change');
    });
    expect(JSON.stringify(log)).toContain('2026-12-22');
  });

  it('찾는 말이 있으면 받은 글에서 칠한다', async () => {
    const { screens } = await expectSame({ html: folded.replace('data-search-query-compact=""', 'data-search-query-compact="문짝이처"'), answers: { [DETAIL]: html(detail) } }, open);
    expect(screens[0]).toContain('<mark');
  });

  it.each([['오류', page(500)], ['끊김', cut]])('%s이면 다시 받는 단추를 보인다', async (_name, broken) => {
    const { screens } = await expectSame({ html: folded, answers: { [DETAIL]: [broken, html(detail)] } }, async (stage) => {
      await open(stage);
      stage.keep();
      await stage.press('.as-card-lazy-retry');
    });
    expect(screens[0]).toContain('재시도');
    expect(screens[1]).toContain('문짝이 처졌음');
  });

  it('다른 접는 칸은 건드리지 않는다', async () => {
    const { log } = await expectSame({ html: board('<details><summary>안내</summary></details>') }, open);
    expect(log).toHaveLength(1);
  });
});

describe('휴대폰을 눕혔을 때의 PC 표', () => {
  const LIST = 'GET /erp/as';
  const empty = board('<div data-as-pc-table-deferred data-as-pc-table-src="/erp/as?tab=incomplete"></div>');
  const full = html(`<main><div class="erp-as-table-wrapper">${table(row())}</div></main>`);

  it('넓으면 바로 표를 받아 끼우고 알린다', async () => {
    const told: string[] = [];
    const note = () => { told.push('끼움'); };
    document.addEventListener('foms:as-pc-table-loaded', note);
    const { screens } = await expectSame({ html: empty, answers: { [LIST]: full, 'POST /api/update_order_field': html('{"success": true}') } }, ({ put }) =>
      put('tr [data-field="as_visit_date"]', '2026-12-22', 'change'));
    document.removeEventListener('foms:as-pc-table-loaded', note);
    expect(screens[0]).toContain('as-row-7');
    expect(told).toEqual(['끼움', '끼움']);
  });

  it('좁으면 받지 않는다', async () => {
    const { log } = await expectSame({ html: empty, wide: false });
    expect(log).toHaveLength(1);
  });

  it('좁다가 넓어지면 그때 받는다', async () => {
    let changed: (() => void)[] = [];
    let wide = false;
    const before = () => {
      changed = [];
      wide = false;
      vi.stubGlobal('matchMedia', () => ({
        get matches() { return wide; }, addEventListener: (_name: string, handler: () => void) => changed.push(handler), removeEventListener: () => undefined,
      }));
    };
    const { log } = await expectSame({ html: empty, before, answers: { [LIST]: full } }, async ({ keep, settle }) => {
      keep();
      wide = true;
      changed.forEach((tell) => tell());
      await settle();
    });
    expect(log).toHaveLength(2);
  });

  it.each([['오류', page(500)], ['표가 없는 답', html('<main>로그인</main>')], ['끊김', cut]])('%s이면 새로고침하라고 적는다', async (_name, answer) => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const { screens } = await expectSame({ html: empty, answers: { [LIST]: answer } });
    expect(screens[0]).toContain('표를 불러오지 못했습니다');
  });
});
