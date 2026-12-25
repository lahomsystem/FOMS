/** 불량을 알리고 시트에 적는 일을 옛 `defect-report` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { at, choose, errorText, isShown, open, reason, report, restart, saved, scene, send, shut, uploadsIn } from './defect-scene';
import { type Seen, type Step, click, ok, play, refuse, sentOf, together, type, wait } from './home-screen';

const URL_OF_1 = '/api/orders/1/production/defect';
const RECENT = '[data-foms-sheet-defect-recent]';
const STATUS = '[data-foms-sheet-status]';
const NET = '[data-foms-sheet-net]';
const PHOTO_FAILED = '사진을 올리지 못했어요. 다시 누르거나 사진을 빼고 알려 주세요.';
const textOf = (selector: string): string => need(document, selector).textContent ?? '';
const keysOf = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === 'fetch')
  .map(([, , init]) => { const { headers } = init as { headers: Record<string, string> }; return headers['Idempotency-Key'] ?? headers['idempotency-key']; });

describe('알리기', () => {
  it('사유만 보내고 시트에 최근 불량을 적은 뒤 닫는다', async () => {
    const seen = await report([saved()], [open, reason(2), send]);
    expect(sentOf(seen)).toEqual([['POST', URL_OF_1, { reason: '파손' }]]);
    expect(textOf(RECENT)).toBe('최근 불량 · 파손 · 홍길동 12/16 14:00');
    expect(textOf(STATUS)).toMatch(/^저장됨 \d\d:\d\d · 불량을 알렸어요$/);
    expect(need(document, STATUS).className).toContain('is-ok');
    expect(isShown()).toBe(false);
  });

  it('메모는 한 줄로 줄이고 100자까지만 보낸다', async () => {
    const seen = await report([saved()], [open, reason(0), type(at('memo'), `  모서리   긁힘 ${'가'.repeat(120)}`), send]);
    const [, , body] = sentOf(seen)[0] as [string, string, { memo: string }];
    expect(body.memo).toHaveLength(100);
    expect(body.memo).toMatch(/^모서리 긁힘 가/);
  });

  it('사진을 먼저 올리고 그 번호를 함께 보낸다', async () => {
    const seen = await report([saved()], [open, reason(0), type(at('memo'), '긁힘'), choose('a.jpg'), send], { uploads: ['saved'] });
    expect(uploadsIn(seen)).toHaveLength(1);
    expect(sentOf(seen)).toEqual([['POST', URL_OF_1, { reason: '자재 불량', memo: '긁힘', attachment_id: 77 }]]);
  });

  it('서버가 최근 불량을 주지 않으면 고른 사유를 적는다', async () => {
    await report([ok(null)], [open, reason(1), send]);
    expect(textOf(RECENT)).toBe('최근 불량 · 가공 오류');
    await report([saved({ at: '언제' })], [open, reason(1), send]);
    expect(textOf(RECENT)).toBe('최근 불량 · 가공 오류');
  });

  it('첫 화면의 공정 탭에서는 누른 시트에만 적는다', async () => {
    // 첫 답은 화면이 열리면서 묻는 공정별 건수의 것이다.
    const seen = await report(['cut', saved()], [click('[data-foms-defect-open]', 1), reason(2), send], { page: 'steps-lead' });
    expect(sentOf(seen).slice(1)).toEqual([['POST', '/api/orders/15/production/defect', { reason: '파손' }]]);
    expect(Array.from(document.querySelectorAll(STATUS), (line) => line.textContent)).toEqual(['', '불량을 알렸어요']);
  });

  it('적을 자리가 없는 시트에서도 알리고 닫는다', async () => {
    const bare = (): void => [RECENT, STATUS, NET].forEach((selector) => need(document, selector).remove());
    await report([saved()], [open, reason(2), send], { before: bare });
    expect(isShown()).toBe(false);
  });

  it('영어 화면에서는 시트에 영어로 적는다', async () => {
    await report([saved({ reason: '파손' })], [open, reason(2), send], { page: 'sheet-english-1' });
    expect(textOf(RECENT) + textOf(STATUS)).not.toMatch(/[가-힣]/);
  });
});

/** 알리기를 누르고, 요청이 나간 뒤 답이 오기 전에 이어서 누른다. */
const sendThen = (...steps: Step[]): Step => async () => {
  send();
  for (let turn = 0; turn < 3; turn += 1) await Promise.resolve();
  steps.forEach((step) => { step(); });
};

describe('보내는 동안', () => {
  const locked: Step[] = [click(at('reason'), 1), click(at('drop')), click(at('pick')), choose('b.jpg'), send];

  it('두 번 눌러도 한 번만 보낸다', async () => {
    const seen = await report([saved()], [open, reason(0), together(send, send)]);
    expect(sentOf(seen)).toHaveLength(1);
    expect(seen.shots[3]?.[0].html).toContain('알리는 중…');
  });

  it('고른 것을 바꾸지 못한다', async () => {
    const seen = await report([saved()], [open, reason(0), choose('a.jpg'), send, ...locked, wait(1000)], { uploads: ['late'] });
    expect(seen.shots[4]?.[1].html).toContain('사진 올리는 중…');
    expect(seen.shots[4]?.[1].html).toContain('aria-busy="true"');
    expect(sentOf(seen)).toEqual([['POST', URL_OF_1, { reason: '자재 불량', attachment_id: 77 }]]);
  });

  it('사진을 올리는 사이에 닫으면 알리지 않는다', async () => {
    const seen = await report([], [open, reason(0), choose('a.jpg'), send, shut, wait(1000)], { uploads: ['late'] });
    expect(sentOf(seen)).toEqual([]);
  });

  it.each(['old', 'new'] as const)('사진을 올리는 사이에 다른 화면으로 가서 새로 열면 앞 불량은 알리지 않는다 (%s)', async (kind) => {
    const move: Step = async () => {
      document.querySelectorAll('[data-foms-prod-sheet-page], [data-foms-defect-report]').forEach((node) => {
        const fresh = node.cloneNode(true) as Element;
        [...fresh.attributes].filter(({ name }) => /-bound$|^data-started-/.test(name)).forEach(({ name }) => { fresh.removeAttribute(name); });
        node.replaceWith(fresh);
      });
      document.dispatchEvent(new CustomEvent('foms:main-content-swapped', { detail: { url: '' } }));
      vi.resetModules();
      if (kind === 'new') await restart();
    };
    const seen = await play(kind, scene([], [open, reason(0), choose('a.jpg'), send, move, open, wait(1000)], { uploads: ['late'] }));
    expect(uploadsIn(seen)).toHaveLength(1);
    expect(sentOf(seen)).toEqual([]);
    expect(isShown()).toBe(true);
    expect(document.body.classList.contains('foms-reason-sheet-open')).toBe(true);
  });

  it('알리는 사이에 닫고 다시 열어도 새 창은 그대로다', async () => {
    const seen = await report([saved()], [open, reason(2), sendThen(shut, open)]);
    expect(sentOf(seen)).toHaveLength(1);
    expect(textOf(RECENT)).toContain('파손');
    expect(isShown()).toBe(true);
  });

  it('알리는 사이에 닫았는데 실패하면 창에 글을 남기지 않는다', async () => {
    const seen = await report([refuse()], [open, reason(2), sendThen(shut)]);
    expect(sentOf(seen)).toHaveLength(1);
    expect(errorText()).toBe('');
  });
});

describe('알리지 못했을 때', () => {
  it('서버가 준 까닭을 창에 보이고 다시 누르게 둔다', async () => {
    const seen = await report([refuse('끝난 주문이에요.'), saved()], [open, reason(0), send, send]);
    expect(seen.shots[3]?.[1].html).toContain('끝난 주문이에요.');
    expect(keysOf(seen)[0]).toBeTruthy();
    expect(new Set(keysOf(seen)).size).toBe(1);
    expect(isShown()).toBe(false);
  });

  it('인터넷이 끊겼으면 연결 표시도 바꾸고, 이어지면 되돌린다', async () => {
    await report(['cut'], [open, reason(0), send]);
    expect(errorText()).toBe('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
    expect([textOf(NET), need(document, NET).classList.contains('is-bad')]).toEqual(['연결 끊김', true]);
    await report(['cut', refuse()], [open, reason(0), send, send]);
    expect(textOf(NET)).toBe('연결 좋음');
  });

  it('앞서 들어간 불량을 바꿔 다시 알리면 이미 알렸다고 한다', async () => {
    await report([[409, { success: false, error: '겹침', code: 'IDEMPOTENCY_KEY_CONFLICT' }]], [open, reason(0), send]);
    expect(errorText()).toBe('이미 알린 불량이에요. 바꾼 내용은 들어가지 않았어요.');
  });

  it('까닭이 없거나 알 수 없는 답이면 정해 둔 글을 보인다', async () => {
    for (const answer of [refuse(null, 500), [502, '<html>'], [200, { success: false }]] as const) {
      await report([answer as never], [open, reason(0), send]);
      expect(errorText()).toBe('알리지 못했어요. 잠시 뒤 다시 눌러 주세요.');
    }
  });

  it('공용 저장 함수가 없는 화면에서도 알린다', async () => {
    await report([saved()], [open, reason(0), send], { noWriter: true });
    expect(isShown()).toBe(false);
    await report(['cut'], [open, reason(0), send], { noWriter: true });
    expect(errorText()).toContain('연결이 끊겼어요');
  });

  it('사진을 못 올리면 알리지 않고 창에 남긴다', async () => {
    for (const how of ['refused', 'no-id', 'none', 'lost'] as const) {
      const seen = await report([], [open, reason(0), choose('a.jpg'), send], { uploads: [how] });
      expect([errorText(), sentOf(seen)]).toEqual([PHOTO_FAILED, []]);
    }
  });

  it('사진 올리는 스크립트가 없어도 까닭을 보인다', async () => {
    await report([], [open, reason(0), choose('a.jpg'), send]);
    expect(errorText()).toBe(PHOTO_FAILED);
  });

  it('이미 올린 사진은 다시 올리지 않고, 바꾼 사진은 새로 올린다', async () => {
    const start = [open, reason(0), choose('a.jpg'), send];
    expect(uploadsIn(await report([refuse(), saved()], [...start, send], { uploads: ['saved'] }))).toHaveLength(1);
    expect(uploadsIn(await report([refuse(), saved()], [...start, choose('b.jpg'), send], { uploads: ['saved', 'saved'] }))).toHaveLength(2);
  });
});
