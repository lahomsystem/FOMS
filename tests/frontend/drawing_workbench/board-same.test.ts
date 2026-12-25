/** 날짜 판을 옛 스크립트와 새 엔트리로 똑같이 누르고, 화면과 저장한 값이 글자 하나까지 같은지 본다. */
import { describe, expect, it } from 'vitest';
import type { Meta, ServerRow, Stage } from '../../../frontend/drawing_workbench/list/board-row';
import { BOTH, click, META, row, type Run, showBoard, STORE_KEY, type } from './board-screen';

const STAGES: Stage[] = ['WAITING', 'IN_PROGRESS', 'RETURNED', 'TRANSFERRED', 'FINAL_WAIT', 'READY', 'PRODUCTION'];
/** 지난주 · 이번 주 · 주말 · 다음 주 · 쉬는 날 · 그 뒤 · 없는 날 · 틀린 날. */
const DAYS = ['2026-03-05', '2026-03-09', '2026-03-10', '2026-03-11', '2026-03-12', '2026-03-13', '2026-03-14', '2026-03-15', '2026-03-16',
  '2026-03-18', '2026-03-20', '2026-03-21', '2026-03-22', '2026-03-23', '2026-04-02', '', '3월 12일'];
const NAMES = ['CLAUDE-TEST-가', 'CLAUDE-TEST-<나> & "다"', "CLAUDE-TEST-'라'"];

/** 씨앗이 같으면 늘 같은 수가 나온다. */
function dice(seed: number): <T>(faces: readonly T[]) => T {
  let state = seed;
  return (faces) => {
    state = (state * 48271) % 2147483647;
    return faces[state % faces.length]!;
  };
}

function rowsOf(seed: number, count: number): ServerRow[] {
  const pick = dice(seed);
  const flag = (): boolean => pick([true, false, false]);
  return Array.from({ length: count }, (_, i) => row(i + 1, pick(STAGES), {
    c: pick(NAMES), sales: pick(['', '홍길동', '<이영희>']), dr: pick(['', '김철수', '김철수, <이영희>']), as: pick([0, 0, 0, 2]),
    day: pick(DAYS), sk: pick(['', '', '상차', '희망일']), bd: pick(DAYS), dl: pick(DAYS), late: flag(), r: pick(['', '1차', '2차 <고침>']),
    f: pick([0, 3]), u: pick([0, 0, 4]), chg: flag(), pend: pick([0, 0, 2]), mine: flag(), act: flag(),
    url: pick([`/erp/drawing-workbench/${i + 1}`, '//evil.test/', 'javascript:1', '', '/a?b="c"&d']), ho: pick(['', '2026-03-09', '틀림']),
  }));
}

/** 누를 수 있는 것을 차례로 눌러 가며 그때마다 화면과 저장한 값을 적는다. */
async function walk(run: Run, rows: ServerRow[], meta: Meta, now?: Date): Promise<string[]> {
  const { root } = await showBoard(run, rows, { meta, now });
  const seen: string[] = [];
  const note = (): void => { seen.push(root.outerHTML, window.sessionStorage.getItem(STORE_KEY)!); };
  const press = (selector: string): void => { click(root, selector); note(); };
  const eachDay = (): void => {
    const days = Array.from(root.querySelectorAll('[data-day]'), (tile) => tile.getAttribute('data-day')!);
    days.forEach((day) => { press(`[data-day="${day}"]`); });
  };
  const eachCard = (): void => {
    const ids = Array.from(root.querySelectorAll('[data-o4]'), (card) => card.getAttribute('data-o4')!);
    ids.forEach((id) => { press(`[data-o4="${id}"]`); });
  };
  note();
  eachDay();
  for (const day of ['late', 'later', 'none', 'we0', '2026-03-12']) {
    press(`[data-day="${day}"]`);
    eachCard();
  }
  press('[data-b3mine]');
  eachDay();
  press('[data-k="dl"]');
  eachDay();
  press('[data-b3mine]');
  press('[data-day="late"]');
  eachCard();
  press('[data-b4-mine]');
  eachDay();
  for (const st of STAGES.filter((one) => one !== 'READY')) press(`[data-st2="${st}"]`);
  press('[data-st2="FINAL_WAIT"]');
  press('[data-st2="PRODUCTION"]');
  press('[data-k="cd"]');
  press('[data-b4-mine]');
  for (const text of ['  <나>', '김철수', '1', '없는 글', '']) {
    type(root, text);
    note();
  }
  return seen;
}

const VIEWS: [string, Meta, number, number][] = [
  ['도면팀', META, 7, 70],
  ['관리자', { ...META, role: 'ADMIN' }, 11, 60],
  ['영업', { ...META, role: 'SALES', can_assign: false }, 23, 60],
  ['담당을 정할 수 없는 사람', { ...META, role: 'OTHER', can_assign: false }, 31, 60],
  ['주문이 하나도 없는 날', META, 1, 0],
  ['일요일', { ...META, today: '2026-03-15' }, 43, 60],
  ['요일 목록이 오지 않은 화면', { today: '2026-03-12', role: 'DRAWING', can_assign: true }, 57, 60],
];

describe('어떻게 눌러도 옛 판과 새 판이 같다', () => {
  it.each(VIEWS)('%s', async (_, meta, seed, count) => {
    const rows = rowsOf(seed, count);
    const views: string[][] = [];
    for (const [, run] of BOTH) views.push(await walk(run, rows, meta));
    expect(views[0]!.length).toBeGreaterThan(80);
    expect(views[1]).toEqual(views[0]);
  });

  it('오늘을 알 수 없으면 기기의 날짜로 그린다', async () => {
    const views: string[][] = [];
    for (const [, run] of BOTH) {
      views.push(await walk(run, rowsOf(71, 60), { role: 'DRAWING', can_assign: true }, new Date(2026, 2, 15, 13, 30)));
    }
    expect(views[0]![0]).toContain('3/15(일)');
    expect(views[1]).toEqual(views[0]);
  });
});
