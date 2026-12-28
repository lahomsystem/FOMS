import { describe, expect, it } from 'vitest';

import { board, row, table, workers } from './pieces';
import { cut, expectSame, json, page } from './support';

const SAVE = 'POST /api/update_order_field';
const INPUT = '.as-construction-worker-input';
const saved = (...names: string[]) => json({ success: true, construction_workers: names });
const one = board(table(row()));

describe('시공자 칸', () => {
  it('이름을 고치고 나가면 확인을 받아 저장한다', async () => {
    const { log } = await expectSame({ html: one, answers: { [SAVE]: saved('이영희') } }, async ({ keep, press, put }) => {
      await press('.as-construction-worker-view');
      keep();
      await put(INPUT, '이영희', 'input', 'blur');
    });
    expect(log.map((one_) => (one_ as unknown[])[0])).toEqual(['GET /api/erp/shipment-settings', '확인', SAVE, '알림']);
  });

  it('엔터를 쳐도 저장한다', async () => {
    await expectSame({ html: one, answers: { [SAVE]: saved('이영희') } }, async ({ press, put, key }) => {
      await press('.as-construction-worker-view');
      await put(INPUT, ' 이영희 ', 'input');
      await key(INPUT, 'Enter');
      await key(INPUT, 'a');
    });
  });

  it('확인 창에서 그만두면 되돌린다', async () => {
    const { log } = await expectSame({ html: one, confirms: [false] }, async ({ press, put }) => {
      await press('.as-construction-worker-view');
      await put(INPUT, '이영희', 'input', 'blur');
    });
    expect(log).toHaveLength(2);
  });

  it('그대로 두고 나가면 보내지 않는다', async () => {
    const { log } = await expectSame({ html: one }, async ({ press, put }) => {
      await press('.as-construction-worker-view');
      await put(INPUT, '김철수', 'blur');
    });
    expect(log).toHaveLength(1);
  });

  it('처음 적을 때는 묻지 않는다', async () => {
    const html = board(table(row({ worker: '' })));
    const { log } = await expectSame({ html, answers: { [SAVE]: saved('홍길동') } }, async ({ keep, press, put }) => {
      await press('.as-btn-add-construction-worker');
      keep();
      await put(INPUT, '홍길동', 'blur');
    });
    expect(log.flat()).not.toContain('확인');
  });

  it('줄을 지우면 공란으로 바꾼다고 묻는다', async () => {
    const { log } = await expectSame({ html: one, answers: { [SAVE]: saved() } }, async ({ send, press }) => {
      await send('.as-btn-remove-construction-worker', new MouseEvent('mousedown', { bubbles: true }));
      await press('.as-btn-remove-construction-worker');
    });
    expect(JSON.stringify(log)).toContain('공란');
  });

  it('여러 사람 가운데 하나를 지운다', async () => {
    const html = board(workers(7, '김철수', '이영희'));
    await expectSame({ html, answers: { [SAVE]: saved('이영희') } }, ({ press }) => press('.as-btn-remove-construction-worker'));
    await expectSame({ html, confirms: [false] }, ({ press }) => press('.as-btn-remove-construction-worker'));
  });

  it.each([
    ['정리한 값', json({ success: true, normalized_value: '이영희, 홍길동' })],
    ['값 없음', json({ success: true })],
    ['거절', json({ success: false, message: '권한이 없습니다.' })],
    ['까닭 없는 거절', json({ success: false }, 400)],
    ['로그인 화면', page(200)],
    ['끊김', cut],
  ])('저장 답이 %s일 때', async (_name, answer) => {
    await expectSame({ html: one, answers: { [SAVE]: answer } }, async ({ press, put }) => {
      await press('.as-construction-worker-view');
      await put(INPUT, '이영희', 'input', 'blur');
    });
  });

  it('저장된 이름을 불러와 고른다', async () => {
    const { screens } = await expectSame({ html: one, answers: { [SAVE]: saved('이영희') } }, async ({ keep, send, press }) => {
      await press('.as-construction-worker-view');
      await send('.as-btn-load-saved-worker', new MouseEvent('mousedown', { bubbles: true }));
      await press('.as-btn-load-saved-worker');
      keep();
      await press('.as-construction-worker-menu button:last-child');
    });
    expect(screens[0]).toContain('as-construction-worker-menu');
  });

  it('불러온 목록은 바깥을 누르거나 다시 누르면 닫힌다', async () => {
    await expectSame({ html: one }, async ({ keep, press, settle }) => {
      await press('.as-btn-load-saved-worker');
      document.body.click();
      await settle();
      keep();
      await press('.as-btn-load-saved-worker');
      await press('.as-btn-load-saved-worker');
    });
  });

  it.each([
    ['비었을 때', json({ success: true, settings: { construction_workers: [] } })],
    ['거절될 때', json({ success: false, message: '권한이 없습니다.' }, 403)],
    ['끊길 때', cut],
  ])('저장된 이름이 %s', async (_name, answer) => {
    await expectSame({ html: one, answers: { 'GET /api/erp/shipment-settings': answer } }, ({ press }) => press('.as-btn-load-saved-worker'));
  });

  it('빈 자리를 누르면 추가 단추를 보였다 숨긴다', async () => {
    await expectSame({ html: board(workers(7, '김철수')) }, async ({ keep, press }) => {
      await press('.as-construction-worker-list');
      keep();
      await press('.as-construction-worker-list');
      keep();
      await press('.as-btn-add-construction-worker');
    });
  });

  it('줄을 여럿 늘려 하나씩 적는다', async () => {
    await expectSame({ html: one, answers: { [SAVE]: [saved('김철수', '이영희'), saved('김철수', '이영희', '홍길동')] } }, async ({ keep, press, put }) => {
      await press('.as-btn-add-construction-worker');
      await put('.as-construction-worker-row:nth-of-type(2) input', '이영희', 'blur');
      keep();
      await press('.as-btn-add-construction-worker');
      await put('.as-construction-worker-row:nth-of-type(3) input', '홍길동', 'blur');
    });
  });
});
