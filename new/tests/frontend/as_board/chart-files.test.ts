import { describe, expect, it } from 'vitest';

import { board, row, table } from './pieces';
import { fileDrag, photoDrag } from './photo-events';
import { cell, chart, entry, file, files, html } from './records';
import { cut, expectSame, json, page, type Options } from './support';

const OPEN = 'GET /erp/as/timeline/7';
const REORDER = 'POST /api/orders/7/attachments/reorder';
const KIND = 'PATCH /api/orders/7/attachments/2';
const at = (id: number, inner = '') => `[data-attachment-id="${id}"] ${inner}`;
const screen = (...all: string[]) => board(table(row({ timeline: cell() })) + chart(entry('L1', '기록', files(...all)) + entry('L2')));
const three = screen(file(1), file(2), file(3));
const refusals = [
  ['까닭 있는 거절', json({ success: false, message: '권한이 없습니다.' }, 403)], ['까닭 없는 거절', json({ success: false }, 400)],
  ['로그인 화면', page(200)], ['권한 없는 화면', page(403)], ['끊김', cut],
] as const;

describe('사진 차례 바꾸기', () => {
  it.each([[2, -1, [2, 1, 3]], [2, 1, [1, 3, 2]]])('%s번을 %s 쪽으로 옮긴다', async (id, dir, ids) => {
    const { log } = await expectSame({ html: three, answers: { [REORDER]: json({ success: true }) } }, ({ press }) => press(at(id, `[data-dir="${dir}"]`)));
    expect(log[1]).toContainEqual({ as_log_id: 'L1', ids });
  });

  it.each([[1, -1], [3, 1]])('끝에 있는 %s번은 %s 쪽으로 옮기지 않는다', async (id, dir) => {
    const { log } = await expectSame({ html: three }, ({ press }) => press(at(id, `[data-dir="${dir}"]`)));
    expect(log).toHaveLength(1);
  });

  it.each([[1, 3, [2, 3, 1]], [3, 1, [3, 1, 2]]])('%s번을 끌어 %s번 자리에 놓는다', async (from, to, ids) => {
    const { log } = await expectSame({ html: three, answers: { [REORDER]: json({ success: true }) } }, async ({ send }) => {
      await send(at(from), photoDrag('dragstart'));
      await send(at(to), photoDrag('dragover'));
      await send(at(to), photoDrag('drop'));
      await send(at(from), photoDrag('dragend'));
    });
    expect(log[1]).toContainEqual({ as_log_id: 'L1', ids });
  });

  it('제자리나 다른 기록에 놓으면 그대로 둔다', async () => {
    const { log } = await expectSame({ html: three }, async ({ send }) => {
      await send(at(1), photoDrag('dragstart'));
      await send(at(1), photoDrag('drop'));
      await send('[data-log-id="L2"]', photoDrag('drop'));
    });
    expect(log).toHaveLength(1);
  });

  it('사진을 끄는 동안에는 파일을 받는 표시를 하지 않는다', async () => {
    const { screens } = await expectSame({ html: three }, async ({ send, keep }) => {
      await send(at(1), photoDrag('dragstart'));
      await send(at(2), fileDrag('dragover'));
      keep();
      await send(at(1), photoDrag('dragend'));
      await send(at(2), fileDrag('dragover'));
    });
    expect(screens[0]).not.toContain('is-drop-over');
    expect(screens[1]).toContain('is-drop-over');
  });

  it.each(refusals)('%s이면 알리고 차트를 다시 받는다', async (_name, answer) => {
    const { log } = await expectSame({ html: three, answers: { [REORDER]: answer, [OPEN]: html(chart()) } }, ({ press }) => press(at(2, '[data-dir="1"]')));
    expect(log[2]).toContain('알림');
    expect(log).toHaveLength(4);
  });
});

describe('도면 표시', () => {
  it.each([false, true])('지금 도면인지(%s)를 뒤집는다', async (drawing) => {
    const { log, screens } = await expectSame({ html: screen(file(2, { drawing })), answers: { [KIND]: json({ success: true }) } }, ({ press }) => press('.as-kind-flip'));
    expect(log[1]).toContainEqual({ as_kind: drawing ? null : 'drawing' });
    expect(screens[0]?.includes('foms-as-kind-tag')).toBe(!drawing);
  });

  it.each([...refusals, ['error 에 적힌 거절', json({ success: false, error: '그림이 아닙니다.' }, 400)] as const])('%s이면 알리고 그대로 둔다', async (_name, answer) => {
    const { log, screens } = await expectSame({ html: screen(file(2)), answers: { [KIND]: answer } }, ({ press }) => press('.as-kind-flip'));
    expect(log[2]).toContain('알림');
    expect(screens[0]).not.toContain('foms-as-kind-tag');
  });
});

describe('파일 열기', () => {
  const viewer: NonNullable<Options['tools']> = (note) => ({ GlobalImageViewer: { open: (...what: unknown[]) => { note('크게 보기', what); } } });
  const mixed = screen(file(1), file(2, { image: false }), file(3));

  it('그림은 같은 기록의 그림끼리 크게 본다', async () => {
    const { log } = await expectSame({ html: mixed, tools: viewer }, ({ press }) => press(at(3, '.as-rchart-file')));
    expect(log[1]).toEqual(['크게 보기', [[
      { url: '/f/1', name: '파일1', type: 'image' }, { url: '/f/3', name: '파일3', type: 'image' },
    ], 1]]);
  });

  it.each([['그림이 아닌 파일', 2, viewer], ['크게 보는 도구가 없는 그림', 3, undefined]])('%s은 새 창으로 연다', async (_name, id, tools) => {
    const { log } = await expectSame({ html: mixed, tools }, ({ press }) => press(at(id, '.as-rchart-file')));
    expect(log[1]).toEqual(['새 창', `/f/${id}`, '_blank', 'noopener']);
  });
});
