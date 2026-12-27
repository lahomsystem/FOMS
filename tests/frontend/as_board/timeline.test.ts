import { describe, expect, it } from 'vitest';

import { board, row, table } from './pieces';
import { cell, chart, entry, html, submit, timeline } from './records';
import { cut, expectSame, json, page } from './support';

const OPEN = 'GET /erp/as/timeline/7';
const LOG = 'POST /api/orders/7/as/log';
const EDIT = 'PATCH /api/orders/7/as/log/';
const listed = (more = {}) => board(table(row({ timeline: cell(more) }), row({ id: 8, timeline: cell({ id: 8 }) })));
const screen = (records = timeline(), more = {}) => board(table(row({ timeline: cell(more) })) + records);
const refusals = [
  ['까닭 있는 거절', json({ success: false, message: '권한이 없습니다.' }, 403)], ['까닭 없는 거절', json({ success: false }, 400)],
  ['로그인 화면', page(200)], ['권한 없는 화면', page(403)], ['끊김', cut],
] as const;

describe('기록 펼치기', () => {
  it.each(['.as-tl-cell__expand', '.as-tl-cell__anchor'])('%s 를 누르면 받아 펼치고 다시 누르면 접는다', async (selector) => {
    const { log, screens } = await expectSame({ html: listed(), answers: { [OPEN]: html(timeline()) } }, async ({ press, keep }) => {
      document.querySelector<HTMLElement>(selector)?.click();
      keep();
      await press('.as-tl-cell');
      await press('.as-tl-cell');
      keep();
    });
    expect(screens[0]).toContain('불러오는 중...');
    expect(log).toHaveLength(3);
  });

  it('기록이 없는 칸도 펼친다', async () => {
    const { log } = await expectSame({ html: listed({ anchor: '', recent: '', count: 0 }), answers: { [OPEN]: html(chart()) } }, ({ press }) => press('.as-tl-cell__empty'));
    expect(log).toHaveLength(2);
  });

  it('칸 안의 링크를 누르면 펼치지 않는다', async () => {
    const { log } = await expectSame({ html: listed() }, ({ press }) => press('.as-tl-cell a'));
    expect(log).toHaveLength(1);
  });

  it('칸 안의 다른 단추를 누르면 펼치지 않는다', async () => {
    const other = listed().replace('<a href="#as-link">링크</a>', '<button type="button" class="other">다른 일</button>');
    const { log } = await expectSame({ html: other }, ({ press }) => press('.as-tl-cell .other'));
    expect(log).toHaveLength(1);
  });

  it.each([['오류', page(500)], ['끊김', cut]])('%s이면 못 불러왔다고 적는다', async (_name, answer) => {
    const { screens } = await expectSame({ html: listed(), answers: { [OPEN]: answer } }, ({ press }) => press('.as-tl-cell'));
    expect(screens[0]).toContain('타임라인을 불러오지 못했습니다.');
  });

  it('찾는 말이 있으면 펼친 기록에서도 칠한다', async () => {
    const searched = listed().replace('data-search-query-compact=""', 'data-search-query-compact="전화함"');
    const { screens } = await expectSame({ html: searched, answers: { [OPEN]: html(timeline()) } }, ({ press }) => press('.as-tl-cell'));
    expect(screens[0]).toContain('<mark');
  });
});

describe('이전 기록 더 보기', () => {
  const more = { [OPEN]: html(timeline({ more: false })) };

  it('적던 글을 지킨다', async () => {
    const { screens } = await expectSame({ html: screen(`<div>${timeline()}</div>`), answers: more }, async ({ put, press }) => {
      await put('.as-timeline__quick-add .as-timeline__text', '적던 글');
      await press('.as-timeline__more');
    });
    expect(screens[0]).toContain('적던 글');
  });

  it.each([true, false])('고치던 기록이 있으면 묻는다(%s)', async (goOn) => {
    const { log } = await expectSame({ html: screen(`<div>${timeline()}</div>`), answers: more, confirms: [goOn] }, async ({ press }) => {
      await press('.as-tl-item__edit');
      await press('.as-timeline__more');
    });
    expect(log).toHaveLength(goOn ? 3 : 2);
  });

  it('못 받으면 단추에 적는다', async () => {
    const { screens } = await expectSame({ html: screen(`<div>${timeline()}</div>`), answers: { [OPEN]: cut } }, ({ press }) => press('.as-timeline__more'));
    expect(screens[0]).toContain('이전 기록을 불러오지 못했습니다.');
  });
});

describe('새 기록', () => {
  const added = json({ success: true, html: entry('L9', '<div>다시</div><div>전화함</div>'), entry: { id: 'L9' } });
  const text = '.as-timeline__quick-add .as-timeline__text';

  it.each([[2, ''], [0, '']])('저장하면 맨 위와 내용 칸에 넣는다(있던 기록 %s개)', async (count) => {
    const records = count ? timeline() : timeline({ first: '', stream: '', more: false });
    const summary = count ? {} : { anchor: '', recent: '', count: 0 };
    const { log, screens } = await expectSame({ html: screen(records, summary), answers: { [LOG]: added } }, async ({ put, send }) => {
      await put('.as-timeline__type', 'call');
      await put(text, ' 다시 전화함 ');
      await send('.as-timeline__quick-add', submit());
    });
    expect(JSON.stringify(log[1])).toContain('"type":"call","text":"다시 전화함"');
    expect(screens[0]).toContain(`타임라인 ${count + 1}`);
  });

  it('이미 칠한 기록은 새 기록을 넣을 때 다시 칠하지 않는다', async () => {
    const searched = screen().replace('data-search-query-compact=""', 'data-search-query-compact="전화"');
    const { screens } = await expectSame({ html: searched, answers: { [LOG]: added } }, async ({ put, send }) => {
      await put(text, '다시 전화함');
      await send('.as-timeline__quick-add', submit());
    });
    expect(screens[0]).toContain('<mark');
    expect(screens[0]).not.toMatch(/<mark[^>]*><mark/);
  });

  it('빈 글은 보내지 않는다', async () => {
    const { log } = await expectSame({ html: screen() }, async ({ put, send }) => {
      await put(text, '   ');
      await send('.as-timeline__quick-add', submit());
    });
    expect(log).toHaveLength(1);
  });

  it('Ctrl+Enter 로 저장하고 그냥 Enter 나 한글을 조합하는 Enter 는 넘긴다', async () => {
    const { log } = await expectSame({ html: screen(), answers: { [LOG]: added } }, async ({ put, key }) => {
      await put(text, '전화함');
      await key(text, 'Enter');
      await key(text, 'Enter', { ctrlKey: true, isComposing: true });
      await key(text, 'Enter', { ctrlKey: true, keyCode: 229 });
      await key(text, 'Enter', { ctrlKey: true });
      await put(text, '또 전화함');
      await key(text, 'Enter', { metaKey: true });
    });
    expect(log).toHaveLength(3);
  });

  it('연달아 눌러도 한 번만 보낸다', async () => {
    const { log } = await expectSame({ html: screen(), answers: { [LOG]: added } }, async ({ put, settle }) => {
      await put(text, '전화함');
      document.querySelector('.as-timeline__quick-add')?.dispatchEvent(submit());
      document.querySelector('.as-timeline__quick-add')?.dispatchEvent(submit());
      await settle();
    });
    expect(log).toHaveLength(2);
  });

  it.each(refusals)('%s이면 알리고 글을 남긴다', async (_name, answer) => {
    const { log, screens } = await expectSame({ html: screen(), answers: { [LOG]: answer } }, async ({ put, send }) => {
      await put(text, '전화함');
      await send('.as-timeline__quick-add', submit());
    });
    expect(JSON.stringify(log.slice(-1))).toContain('경고');
    expect(screens[0]).toContain('전화함|');
  });

  it('자주 쓰는 글은 적던 글 뒤에 잇는다', async () => {
    const { screens } = await expectSame({ html: screen() }, async ({ press }) => {
      await press('.as-tl-preset');
      await press('.as-tl-preset');
    });
    expect(screens[0]).toContain('고객 부재중, 재연락 예정 고객 부재중, 재연락 예정');
  });
});

describe('기록 고치기와 지우기', () => {
  const form = '.as-tl-item__edit-form';
  const change = (item: string, value: string) => async ({ press, put, keep, send }: Parameters<NonNullable<Parameters<typeof expectSame>[1]>>[0]) => {
    await press(`${item} .as-tl-item__edit`);
    await press(`${item} .as-tl-item__edit`);
    keep();
    await put(`${form} .as-timeline__text`, value);
    await send(form, submit());
  };

  it.each([['A1', '처음 글'], ['L2', '최근 글'], ['L1', '묵은 글']])('%s 를 고치면 비치는 줄만 내용 칸도 바뀐다', async (id, text) => {
    const answers = { [EDIT + id]: json({ success: true, html: entry(id, text) }) };
    const { screens } = await expectSame({ html: screen(), answers }, change(`[data-log-id="${id}"]`, text));
    expect(screens[1]?.split(text)).toHaveLength(id === 'L1' ? 2 : 3);
  });

  it('칠한 표시는 벗기고 서식은 살려 고친다', async () => {
    const marked = timeline({ first: entry('A1', '<b>문짝</b> <mark class="as-search-highlight">처짐</mark>') });
    const { screens } = await expectSame({ html: screen(marked) }, change('[data-log-id="A1"]', ''));
    expect(screens[0]).toContain('<b>문짝</b> 처짐|');
  });

  it('취소하면 되돌린다', async () => {
    await expectSame({ html: screen() }, async ({ press }) => {
      await press('.as-tl-item__edit');
      await press('.as-tl-item__edit-cancel');
    });
  });

  it('Ctrl+Enter 로도 저장한다', async () => {
    const answers = { [`${EDIT}A1`]: json({ success: true, html: entry('A1', '새 글') }) };
    const { log } = await expectSame({ html: screen(), answers }, async ({ press, key }) => {
      await press('.as-tl-item__edit');
      await key(`${form} .as-timeline__text`, 'Enter', { ctrlKey: true });
    });
    expect(log).toHaveLength(2);
  });

  it.each(refusals)('고치기가 %s이면 알리고 칸을 열어 둔다', async (_name, answer) => {
    const { screens } = await expectSame({ html: screen(), answers: { [`${EDIT}A1`]: answer } }, change('[data-log-id="A1"]', '새 글'));
    expect(screens[1]).toContain('as-tl-item__edit-form');
  });

  it('지우면 서버가 그린 내용 칸으로 바꾼다', async () => {
    const answers = { 'POST /api/orders/7/as/log/L2/delete': json({ success: true, cell_html: cell({ recent: '자재 주문', count: 1 }) }) };
    const { screens } = await expectSame({ html: screen(), answers }, ({ press }) => press('[data-log-id="L2"] .as-tl-item__delete'));
    expect(screens[0]).toContain('타임라인 1');
  });

  it('지우지 않겠다고 하면 그대로 둔다', async () => {
    const { log } = await expectSame({ html: screen(), confirms: [false] }, ({ press }) => press('.as-tl-item__delete'));
    expect(log).toHaveLength(2);
  });

  it.each(refusals)('지우기가 %s이면 알린다', async (_name, answer) => {
    const { log } = await expectSame({ html: screen(), answers: { 'POST /api/orders/7/as/log/A1/delete': answer } }, ({ press }) => press('.as-tl-item__delete'));
    expect(JSON.stringify(log.slice(-1))).toContain('경고');
  });

  it('회차 차트에서는 고치거나 지운 뒤 차트를 다시 받는다', async () => {
    const answers = {
      [`${EDIT}L1`]: json({ success: true, html: '' }), 'POST /api/orders/7/as/log/L1/delete': json({ success: true, cell_html: cell() }), [OPEN]: html(chart()),
    };
    const { log } = await expectSame({ html: screen(chart()), answers }, async (stage) => {
      await change('[data-log-id="L1"]', '새 글')(stage);
      await stage.press('.as-tl-item__delete');
    });
    expect(log).toHaveLength(6);
  });
});
