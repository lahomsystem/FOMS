import { expect, describe, it } from 'vitest';
import { changed, click, play, refuse, type Seen, sentOf, type Step, together } from './home-screen';
import { callParts, find, history, parts, startParts, textOf } from './sheet-parts-scene';

const OPEN = click('[data-foms-sheet-loglink]');
const LIST = '[data-foms-sheet-log]';
const lines = (): string[] => Array.from(document.querySelectorAll(`${LIST} li`), (row) => row.textContent ?? '');
const drawing = (nth: number): string => `orders/1/drawing/${nth}.png`;
const at = (time: string, day = 15): string => `2026-12-${day}T${time}:00Z`;
const people = { by_name: '홍길동' };

/** 한 도면에 일어날 수 있는 모든 일. */
const EVENTS = [
  { kind: 'take', at: at('00:05'), ...people },
  { kind: 'join', at: at('01:10'), by_name: '김철수' },
  { kind: 'basic', at: at('02:00'), ...people },
  { kind: 'done', at: at('15:30'), ...people, holder_name: '김철수' },
  { kind: 'check', at: at('16:00'), ...people, holder_name: '홍길동' },
  { kind: 'undo', at: null, ...people },
  { kind: 'takeover', at: at('03:00', 16), by_name: '홍길동', to_name: '김철수', from_name: '이영희' },
  { kind: 'takeover', at: at('03:01', 16), by_name: '홍길동', to_name: '이영희' },
  { kind: 'takeover', at: at('03:02', 16), by_name: '홍길동' },
  { kind: 'takeover', at: at('03:03', 16) },
  { kind: 'takeover', at: at('03:04', 16), to_name: '박길' },
  { kind: 'takeover', at: at('03:05', 16), to_name: 'Kim' },
  { kind: 'remove', at: at('04:00', 16), ...people, target_name: '김철수' },
  { kind: 'release', at: at('04:01', 16), target_name: '김철수' },
  { kind: 'release', at: at('04:02', 16), ...people, target_name: '홍길동' },
  { kind: 'step_on', at: at('05:00', 16), via: 'part_marks' },
  { kind: 'step_off', at: at('05:01', 16), via: 'part_marks' },
  { kind: 'step_on', at: at('05:02', 16), ...people, via: 'hand' },
  { kind: 'step_off', at: at('05:03', 16), ...people },
  { kind: 'no_assembly', at: at('06:00', 16), ...people, word: '조립 없음' },
  { kind: 'no_assembly', at: at('06:01', 16), ...people, word: '조립 없음 취소' },
  { kind: 'moved', at: '알 수 없는 때', ...people },
].map((item) => ({ part: 'cut', drawing_key: drawing(1), ...item }));

/** 묶음의 차례와 머리글. 서버가 준 차례는 뒤섞여 있다. */
const PLACES = [
  { part: 'inspect', drawing_key: drawing(2) }, { part: 'cut', drawing_key: 'orders/1/drawing/old.png' }, { part: 'cut', drawing_key: 'orders/1/drawing/gone.png' },
  { part: 'assemble', drawing_key: '' }, { part: 'cut', drawing_key: drawing(3) }, { part: 'cut', drawing_key: drawing(1) }, { part: 'edge', drawing_key: '@order' },
  { part: 'paint', drawing_key: drawing(1) }, {}, { part: 'cut', drawing_key: drawing(3) },
].map((place, nth) => ({ kind: 'done', by_name: '홍길동', at: at(`0${nth}:00`), ...place }));

const plantGone = (): void => {
  const list = find(LIST);
  const keys = JSON.parse(list.getAttribute('data-foms-sheet-log-keys') ?? '{}') as object;
  list.setAttribute('data-foms-sheet-log-keys', JSON.stringify({ ...keys, cancel_keys: ['orders/1/drawing/gone.png'] }));
};
const open = (items: unknown[], page = 'sheet-lead-1', steps: Step[] = [OPEN]): Promise<Seen> => parts(page, [history(items)], steps, { before: plantGone });

describe('바뀐 기록', () => {
  it('처음 펼칠 때 한 번만 받는다', async () => {
    const seen = await open([EVENTS[0]], 'sheet-lead-1', [OPEN, OPEN, OPEN]);
    expect(sentOf(seen)).toEqual([['GET', '/api/production/part-history?order_id=1', null]]);
    expect(seen.shots[1]?.[0].html).toContain('불러오는 중…');
    expect(changed(seen)).toEqual([true, true, true]);
    expect(find(LIST).hidden).toBe(false);
    expect(find('[data-foms-sheet-loglink]').getAttribute('aria-expanded')).toBe('true');
    expect(lines()).toEqual(['재단 도면 1/3: 홍길동 시작 12/15 09:05']);
  });

  it('일마다 다른 글을 이어 적는다', async () => {
    await open(EVENTS);
    expect(lines()).toHaveLength(1);
    for (const text of [
      '홍길동 시작 12/15 09:05 → 김철수 같이 작업 10:10 → 홍길동 기본 11:00', '홍길동 (김철수 대신) 완료 12/16 00:30 → 홍길동 완료 01:00 → 홍길동 완료 취소 →',
      '홍길동: 이영희 → 김철수로 바뀜 12:00 → 홍길동: 이영희로 바뀜 12:01 → 홍길동으로 바뀜 12:02 → 바뀜 12:03 → 박길로 바뀜 12:04 → Kim으로 바뀜 12:05',
      '김철수 시작 취소 (홍길동) 13:00 → 김철수 시작 취소 13:01 → 홍길동 시작 취소 13:02', '도면 모두 완료 14:00 → 도면 미완료 — 완료 취소 처리 14:01',
      '홍길동 조립 없음 15:00 → 홍길동 조립 없음 취소 15:01 → 홍길동 moved',
    ]) expect(lines()[0]).toContain(text);
  });

  it('공정과 도면 차례로 묶고 머리에 자리를 적는다', async () => {
    await open(PLACES);
    expect(lines().map((line) => line.split(':')[0])).toEqual([
      ' 칸', 'paint 도면 1/3', '재단 옛 도면', '재단 취소된 도면', '재단 도면 1/3', '재단 도면 3/3', '엣지 도면 없음', '조립 칸', '검수 도면 2/3']);
  });

  it('영어 화면이면 이름만 빼고 영어로 적는다', async () => {
    await open([...EVENTS, ...PLACES], 'sheet-english-1');
    expect(lines().join('\n').replace(/홍길동|김철수|이영희|박길/g, '')).not.toMatch(/[가-힣]/);
    expect(find(`${LIST} li`).getAttribute('translate')).toBe('no');
  });

  it('기록이 없으면 없다고 적는다', async () => {
    await open([]);
    expect(lines()).toEqual(['아직 기록이 없어요.']);
    await parts('sheet-lead-1', [[200, { success: true }]], [OPEN], { before: () => find(LIST).removeAttribute('data-foms-sheet-log-keys') });
    expect(lines()).toEqual(['아직 기록이 없어요.']);
  });

  it('못 받으면 까닭을 적고, 다시 펼칠 때 또 받는다', async () => {
    const seen: string[][] = [];
    const again = [OPEN, () => { seen.push(lines()); }, OPEN];
    await parts('sheet-lead-1', [refuse('주문이 없어요', 404), refuse('', 500), [502, '<html>'], 'cut', history([null])],
      [...again, ...again, ...again, ...again, ...again]);
    expect(seen.slice(-5)).toEqual([['주문이 없어요'], ['기록을 못 불러왔어요. 다시 눌러 주세요.'], ['기록을 못 불러왔어요. 다시 눌러 주세요.'],
      ['연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'], ['연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.']]);
  });

  it('기록 칸이 없는 화면이면 아무 일도 없다', async () => {
    const seen = await parts('sheet-lead-1', [], [OPEN, click('.foms-prod-page__side')], { before: () => find(LIST).remove() });
    expect(changed(seen)).toEqual([false, false]);
  });

  it('PC 도면 목록 창에도 같은 글을 그린다', async () => {
    await parts('sheet-lead-1', [], [callParts((own) => own.renderLog(find(LIST), [{ ...EVENTS[0], kind: 'done' }], []))]);
    expect(lines()).toEqual(['재단 옛 도면: 홍길동 완료 12/15 09:05']);
  });

  it('떠난 화면의 듣기는 남지 않는다', async () => {
    const leave = (): void => {
      const root = find('[data-foms-prod-sheet-page]');
      const parent = root.parentElement;
      root.remove();
      document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
      parent?.append(root);
    };
    await play('new', { page: 'sheet-lead-1', scripts: ['sheet-parts'], swap: { 'sheet-parts': startParts }, steps: [together(leave, OPEN)] });
    expect(find(LIST).hidden).toBe(true);
    expect(textOf(LIST)).toBe('');
  });
});
