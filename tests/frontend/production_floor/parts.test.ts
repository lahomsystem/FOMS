import { describe, expect, it, vi } from 'vitest';
import { countReloads, board, cardOf, close, keyOf, MATE, ME, modalHidden, modalText, no, press, run, saved, statusText } from './board-parts-scene';
import { changed, click, key, refuse, sentOf, together, wait } from './home-screen';

const MARK = '/api/production/part-marks';
const body = (seen: Awaited<ReturnType<typeof board>>, nth = 0) => (sentOf(seen)[nth] as unknown[])[2];

describe('파트 직원이 도면을 처리한다', () => {
  it('작업을 시작한다', async () => {
    const seen = await board('board-cutter', [saved('1/3', 'need', [ME])], [press('1/3', 'take'), run]);
    expect(sentOf(seen)[0]).toEqual(['POST', MARK, {
      order_id: 1, drawing_key: keyOf('1/3'), part: 'cut', action: 'take', seen: 'none', seen_me: 'none',
    }]);
    expect(changed(seen)).toEqual([true, true]);
    expect(modalHidden()).toBe(true);
    expect(statusText()).toContain('시작했어요');
  });

  it('첫 도면을 시작하면 그 주문의 첫 도면 표시를 떼고 제작 시작도 알린다', async () => {
    await board('board-cutter', [saved('2/2', 'need', [ME], { run_started: true })], [press('2/2', 'take'), run]);
    expect(cardOf('2/1').hasAttribute('data-pp-first')).toBe(false);
    expect(statusText()).toContain('제작 시작도 같이 됐어요');
  });

  it('기본으로 처리한다', async () => {
    const seen = await board('board-cutter', [saved('29/2', 'basic', [], { mark: { state: 'basic', basic_by_user_id: 13 } })], [press('29/2', 'basic'), run]);
    expect(body(seen)).toMatchObject({ action: 'basic', seen: 'none' });
    expect(statusText()).toBe('기본으로 처리했어요');
    expect(cardOf('29/2').getAttribute('data-in-done')).toBe('1');
  });

  it('남이 하는 도면에 같이 들어간다', async () => {
    const seen = await board('board-cutter', [saved('1/2', 'need', [MATE, ME])], [press('1/2', 'join'), run]);
    expect(body(seen)).toMatchObject({ seen: 'need', seen_by: 15 });
    expect(statusText()).toContain('같이 작업 시작했어요');
  });

  it('남이 잡은 도면의 담당을 바꾼다', async () => {
    const seen = await board('board-cutter', [saved('1/2', 'need', [ME], { notice: '시험보조 님이 잡고 있던 도면이에요.' })], [press('1/2', 'held'), run]);
    expect(body(seen)).toMatchObject({ action: 'takeover', seen: 'need', seen_by: 15 });
    expect(statusText()).toBe('담당 바꿨어요 · 내 공정에 담았어요');
    expect(document.body.textContent).toContain('잡고 있던 도면이에요.');
  });

  it('완료를 취소하고, 제작 시작까지 취소되면 첫 도면 표시를 다시 붙인다', async () => {
    const preview = { run_cancelled: true };
    const seen = await board('board-cutter', [[200, { success: true, data: preview }], saved('3/1', 'none', [], preview)], [press('3/1', 'undo'), run]);
    expect(sentOf(seen).map((sent) => (sent as unknown[])[0])).toEqual(['GET', 'POST']);
    expect(body(seen, 1)).toMatchObject({ action: 'undo', seen: 'done', seen_cancel: true });
    expect(cardOf('3/1').getAttribute('data-pp-first')).toBe('1');
    expect(statusText()).toContain('제작 시작도 같이 취소됐어요');
  });

  it('내 공정에서 내 작업을 끝낸다', async () => {
    const seen = await board('mine-cutter', [saved('14/1', 'done', [{ ...ME, done: true }])], [press('14/1', 'done'), run]);
    expect(body(seen)).toMatchObject({ order_id: 14, part: 'cut', action: 'done', seen: 'need', seen_me: 'held' });
    expect(changed(seen)).toEqual([true, true]);
    expect(statusText()).toContain('완료했어요');
  });

  it('다른 날짜 칸에 있는 내 도면도 끝낸다', async () => {
    const seen = await board('board-assembler', [saved('1/1', 'done')], [press('1/1', 'done'), run]);
    expect(body(seen)).toMatchObject({ part: 'assemble', action: 'done' });
    expect(cardOf('1/1').getAttribute('data-state')).toBe('done');
  });
});

describe('확인 창', () => {
  it('단추 · 바깥 · Esc 로 닫으면 아무것도 보내지 않는다', async () => {
    const seen = await board('board-cutter', [], [
      press('1/3', 'take'), close, press('1/3', 'take'), click('[data-pp-modal]'), press('1/3', 'basic'), key('Escape'), close, run,
    ]);
    expect(sentOf(seen)).toEqual([]);
    expect(changed(seen).slice(0, 6)).toEqual([true, true, true, true, true, true]);
    expect(modalHidden()).toBe(true);
  });

  it('두 번 눌러도 한 번만 보내고, 저장하는 동안에는 닫히지 않는다', async () => {
    const seen = await board('board-cutter', [saved('1/3', 'need', [ME])], [press('1/3', 'take'), together(run, run, close, key('Escape'))]);
    expect(sentOf(seen)).toHaveLength(1);
    expect(seen.shots[2]?.[0].html).toContain('저장');
  });

  it('저장하는 사이 다른 카드를 누르면 새 창이 뜬다', async () => {
    const seen = await board('board-cutter', [saved('1/3', 'need', [ME])], [press('1/3', 'take'), together(run, press('2/1', 'basic')), run]);
    expect(changed(seen).slice(0, 2)).toEqual([true, true]);
  });
});

describe('서버가 받아 주지 않는다', () => {
  it('그사이 바뀌었으면 서버 글과 지금 모습을 보인다', async () => {
    const seen = await board('board-cutter', [no('시험보조 님이 먼저 시작했어요.', { mark: { state: 'need', picked_by_name: '시험보조' } })], [press('1/3', 'take'), run, close]);
    expect(seen.shots[2]?.[1].html).toContain('시험보조 님이 먼저 시작했어요.');
    expect(cardOf('1/3').getAttribute('data-state')).toBe('need');
    expect(cardOf('1/3').classList.contains('is-other')).toBe(true);
  });

  it('보류된 주문이면 카드를 바로 다시 받는다', async () => {
    const seen = await board('board-cutter', [no('보류 중이에요.', { code: 'HOLD_ACTIVE' }), refuse()], [press('1/3', 'take'), run]);
    expect(sentOf(seen)).toHaveLength(2);
    expect(modalText()).toContain('보류 중이에요.');
  });

  it('창에 보인 것과 달라 멈추면 창을 둔 채 다시 묻는다', async () => {
    const preview = (yes: boolean): [number, unknown] => [200, { success: true, data: { run_cancelled: yes } }];
    const seen = await board('board-cutter', [
      preview(false), no('제작 시작도 같이 취소돼요.', { code: 'CANCEL_NOTICE_STALE' }), refuse(), preview(true),
    ], [press('3/1', 'undo'), run]);
    expect(sentOf(seen)).toHaveLength(4);
    expect(modalHidden()).toBe(false);
  });

  it('권한이 없거나 답이 이상하면 창에 그 까닭을 보인다', async () => {
    const answers = [no('반장만 할 수 있어요.', null, 403), refuse('서버가 바빠요.', 500), [500, { message: '점검 중' }] as [number, unknown],
      [200, { success: 'yes' }] as [number, unknown], 'cut' as const];
    const again = answers.flatMap(() => [press('1/3', 'take'), run, close]);
    const seen = await board('board-cutter', answers, again);
    expect(sentOf(seen)).toHaveLength(5);
    const texts = [2, 5, 8, 11, 14].map((shot) => seen.shots[shot]?.[1].html ?? '');
    expect(texts[0]).toContain('반장만 할 수 있어요.');
    expect(texts[1]).toContain('서버가 바빠요.');
    expect(texts[2]).toContain('점검 중');
    expect(texts[4]).toContain('연결이 끊겼어요.');
  });

  it.each([['답이 없으면', {}], ['답의 본문이 오지 않으면', { half: true }], ['공용 저장 함수가 없어도', { noWriter: true }]])(
    '%s 20초 뒤에 단추를 풀고 알린다. 다시 눌러 성공하면 화면을 새로 받는다', async (_name, { half, ...more }: { half?: boolean; noWriter?: boolean }) => {
      const watch = countReloads();
      const before = (): void => {
        const real = window.fetch;
        let first = true;
        vi.stubGlobal('fetch', (...args: Parameters<typeof fetch>) => {
          if (!first) return real(...args);
          first = false;
          return half ? Promise.resolve(new Response(new ReadableStream())) : new Promise(() => undefined);
        });
      };
      const seen = await board('board-cutter', [saved('1/3', 'need', [ME])],
        [watch.first, press('1/3', 'take'), run, wait(19_999), wait(1), run], { ...more, before });
      const html = seen.shots.map(([, later]) => later.html);
      expect(html[4]).toContain('저장하는 중…');
      expect(html[5]).toContain('응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.');
      expect(html[5]).not.toContain('저장하는 중…');
      expect(modalHidden()).toBe(true);
      expect(statusText()).toContain('시작했어요');
      expect(watch.reloads()).toBe(2);
    });

  it('공용 저장 함수가 없으면 바로 보낸다', async () => {
    const answers = [saved('1/3', 'need', [ME]), refuse('안 돼요', 400), [502, '<html>'] as [number, unknown], [200, 'null'] as [number, unknown], 'cut' as const];
    const again = ['2/1', '2/2', '2/1', '2/2'].flatMap((spot) => [press(spot, 'take'), run, close]);
    const seen = await board('board-cutter', answers, [press('1/3', 'take'), run, ...again], { noWriter: true });
    expect(sentOf(seen)).toHaveLength(5);
    expect(seen.shots[4]?.[1].html).toContain('안 돼요');
    expect(seen.shots[7]?.[1].html).toContain('연결이 끊겼어요.');
  });
});
