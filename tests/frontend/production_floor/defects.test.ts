/** 불량 탭의 [처리했어요] · [처리 취소] · 사진 크게 보기를 옛 `defects` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { type Answer, type Scene, type Seen, type Step, click, ok, plain, refuse, same, sentOf, together, wait } from './home-screen';
import { STATUS, textOf } from './home-scene';

const LIST = '[data-foms-defect-list]';
/** 받아 둔 화면의 첫 줄은 처리하기 전이고, 둘째 줄은 처리한 것이다. */
const TODO = '[data-foms-defect="2"]';
const DONE = '[data-foms-defect="1"]';
const actIn = (row: string): string => `${row} [data-foms-defect-act]`;
const endOf = (row: string): string => textOf(`${row} .fdf-end`);
const urlOf = (id: number): string => `/api/orders/7/production/defects/${id}/resolve`;
const RESOLVE = click(actIn(TODO));
const CANCEL = click(actIn(DONE));

/** 옛 스크립트가 저만 읽으려고 목록에 남기는 표시를 똑같이 붙이고 새것을 시작한다. */
async function start(): Promise<void> {
  document.querySelector(LIST)?.setAttribute('data-foms-defects-bound', '1');
  (await import('../../../frontend/production_floor/defects/defects')).startDefects();
}

const play = (answers: Answer[], steps: Step[], more: Partial<Scene> = {}): Promise<Seen> => same({
  // 첫 답은 화면이 열리면서 묻는 공정별 건수의 것이다.
  page: 'defects-lead', swap: { defects: start }, answers: ['cut', ...answers], steps, ...more,
});
const saves = (seen: Seen): unknown[] => sentOf(seen).slice(1);
const by = (name?: string, at?: string): Answer => ok({ defect: { resolved: true, by: name, at_label: at } });
const undone = ok({ defect: { resolved: false } });

const useName = (name: string) => (): void => {
  document.querySelectorAll('[data-foms-defect]').forEach((row) => { row.setAttribute('data-foms-defect-name', name); });
};
/** 시간대가 다른 컴퓨터에서도 같은 때가 나오게 그 컴퓨터의 시각으로 맞춘다. */
const atFivePastNine = { before: (): void => { vi.setSystemTime(new Date(2026, 11, 6, 9, 5)); } };
/** 영어로 보는 계정의 표를 화면에 심는다. 받아 둔 영어 화면에는 불량 탭이 없다. */
const useEnglish = (words: Record<string, string>) => (): void => {
  need(document, '.foms-prod-home-page').setAttribute('data-foms-prod-words', JSON.stringify(words));
};

describe('처리했어요', () => {
  it('누르면 바로 흐려지고, 답이 오면 서버가 준 이름과 때로 바뀐다', async () => {
    const seen = await play([by('김철수', '12/6 09:04')], [RESOLVE], atFivePastNine);
    expect(saves(seen)).toEqual([['POST', urlOf(2), { done: true }]]);
    expect(seen.shots[1]?.[0].html).toContain('<b>시험반장 처리</b><small>12/6 09:05</small>');
    expect(seen.shots[1]?.[0].html).toContain('aria-busy="true"');
    expect(endOf(TODO)).toBe('김철수 처리12/6 09:04처리 취소');
    expect(need(document, TODO).className).toContain('is-done');
    expect(textOf(STATUS)).toBe('시험손님불량 불량을 처리했어요');
  });

  it('이름과 때가 비어 와도 끝 칸을 그린다', async () => {
    await play([by()], [RESOLVE]);
    expect(endOf(TODO)).toBe('처리처리 취소');
  });

  it('서버가 불량을 주지 않으면 먼저 그린 대로 둔다', async () => {
    await play([ok(null)], [RESOLVE], atFivePastNine);
    expect(endOf(TODO)).toBe('시험반장 처리12/6 09:05처리 취소');
    await play([ok({ defect: { by: '김철수' } })], [RESOLVE], atFivePastNine);
    expect(endOf(TODO)).toBe('시험반장 처리12/6 09:05처리 취소');
  });

  it('손님 이름이 없으면 이름 없이 알린다', async () => {
    const seen = await play([by('홍길동'), undone], [RESOLVE, CANCEL], { before: useName('') });
    expect(seen.shots[1]?.[1].html).toContain('>불량을 처리했어요<');
    expect(textOf(STATUS)).toBe('불량 처리를 취소했어요');
  });

  it('답을 기다리는 동안 또 누르면 버린다', async () => {
    const seen = await play([by('홍길동')], [together(RESOLVE, RESOLVE)]);
    expect(saves(seen)).toHaveLength(1);
  });

  it('줄마다 따로 저장한다', async () => {
    const seen = await play([by('홍길동'), undone], [together(RESOLVE, CANCEL)]);
    expect(saves(seen)).toEqual([['POST', urlOf(2), { done: true }], ['POST', urlOf(1), { done: false }]]);
  });

  it('단추에 초점이 있었으면 새로 그린 단추로 옮긴다', async () => {
    const focus: Step = () => need(document, actIn(TODO)).focus();
    const seen = await play([by('홍길동'), refuse()], [focus, RESOLVE, RESOLVE]);
    expect(seen.shots.slice(1).map(([, { focus: at }]) => /act="(\w+)"/.exec(at)?.[1])).toEqual(['resolve', 'unresolve', 'unresolve']);
    const unfocused = await play([by('홍길동')], [RESOLVE]);
    expect(unfocused.shots[1]?.[1].focus).not.toContain('data-foms-defect-act');
  });
});

describe('처리 취소', () => {
  it('누르면 처리하기 전으로 돌아가고, 이어서 다시 처리할 수 있다', async () => {
    const seen = await play([undone, by('홍길동', '12/16 14:00')], [CANCEL, CANCEL]);
    expect(saves(seen)).toEqual([['POST', urlOf(1), { done: false }], ['POST', urlOf(1), { done: true }]]);
    expect(seen.shots[1]?.[1].html).toContain('시험손님불량 불량 처리를 취소했어요');
    expect(endOf(DONE)).toBe('홍길동 처리12/16 14:00처리 취소');
  });

  it('실패하면 먼저 처리한 사람과 때를 그대로 되돌린다', async () => {
    const seen = await play([refuse('이미 취소했어요.')], [CANCEL]);
    expect(seen.shots[1]?.[0].html).not.toContain('시험반장 처리');
    expect(endOf(DONE)).toBe('시험반장 처리12/15 15:20처리 취소');
    expect(need(document, DONE).className).toContain('is-done');
    expect(need(document, DONE).hasAttribute('aria-busy')).toBe(false);
  });
});

describe('저장하지 못했을 때', () => {
  const failed = async (answer: Answer, more: Partial<Scene> = {}): Promise<string> => {
    await play([answer], [RESOLVE], more);
    expect(endOf(TODO)).toBe('처리했어요');
    expect(need(document, TODO).className).not.toContain('is-done');
    expect(need(document, STATUS).className).toContain('is-bad');
    return textOf(STATUS);
  };
  const LOST = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
  const FAILED = '처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.';

  it('서버가 준 까닭을 그대로 보인다', async () => {
    expect(await failed(refuse('불량 기록을 찾을 수 없어요.', 404))).toBe('불량 기록을 찾을 수 없어요.');
  });

  it('인터넷이 끊겼으면 다시 눌러 달라고 한다', async () => {
    expect(await failed('cut')).toBe(LOST);
  });

  it('까닭이 글이 아니거나 알 수 없는 답이면 정해 둔 글을 보인다', async () => {
    expect(await failed(refuse(null, 500))).toBe(FAILED);
    expect(await failed(refuse({ code: 'INTERNAL', message: '서버 오류' }, 500))).toBe(FAILED);
    expect(await failed([502, '<html>'])).toBe(FAILED);
    expect(await failed([200, {}])).toBe(FAILED);
  });

  it('공용 저장 함수가 없는 화면에서도 똑같이 한다', async () => {
    const noWriter = { noWriter: true };
    expect(await failed(refuse('못 합니다'), noWriter)).toBe('못 합니다');
    expect(await failed('cut', noWriter)).toBe(LOST);
    expect(await failed([200, '<html>'], noWriter)).toBe(FAILED);
    await play([by('홍길동', '12/16 14:00')], [RESOLVE], noWriter);
    expect(endOf(TODO)).toBe('홍길동 처리12/16 14:00처리 취소');
  });
});

describe('상태 줄', () => {
  const shown = (seen: Seen, text: string): boolean[] => seen.shots.slice(1).map(([, { html }]) => html.includes(text));

  it('잘됐다는 글은 4초, 안됐다는 글은 10초 뒤에 지운다', async () => {
    expect(shown(await play([by('홍길동')], [RESOLVE, wait(3999), wait(1)]), '불량을 처리했어요')).toEqual([true, true, false]);
    expect(shown(await play([refuse()], [RESOLVE, wait(9999), wait(1)]), '못 합니다')).toEqual([true, true, false]);
    expect(need(document, STATUS).className).not.toContain('is-bad');
  });

  it('다시 누르면 그때부터 센다', async () => {
    const seen = await play([refuse(), refuse()], [RESOLVE, wait(6000), RESOLVE, wait(6000), wait(4000)]);
    expect(shown(seen, '못 합니다')).toEqual([true, true, true, true, false]);
  });

  it('그사이 다른 글이 오면 그 글을 두고 간다', async () => {
    const rewrite: Step = () => { need(document, STATUS).textContent = '다른 글'; };
    await play([refuse()], [RESOLVE, rewrite, wait(10000)]);
    expect(textOf(STATUS)).toBe('다른 글');
  });

  it('되돌리기와 실패 표시가 남아 있으면 걷어 낸다', async () => {
    await play([by('홍길동')], [() => need(document, STATUS).classList.add('is-undo', 'is-bad'), RESOLVE]);
    expect(need(document, STATUS).className).not.toMatch(/is-undo|is-bad/);
  });

  it('상태 줄이나 불량 목록이 없는 화면에서도 멈추지 않는다', async () => {
    await play([by('홍길동')], [RESOLVE], { before: () => need(document, STATUS).remove() });
    expect(endOf(TODO)).toContain('홍길동 처리');
    const seen = await play([], [], { before: () => need(document, LIST).remove() });
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });
});

it('영어 화면에서는 단추와 글이 영어로 나온다', async () => {
  const words = {
    '{name} 처리': 'Resolved by {name}', 처리: 'Resolved', '처리 취소': 'Cancel resolved', 처리했어요: 'Resolve',
    '{name} 불량을 처리했어요': '{name} · defect resolved', '처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.': 'Could not save.',
  };
  await play([by('홍길동', '12/16 14:00')], [RESOLVE], { before: useEnglish(words) });
  expect(endOf(TODO)).toBe('Resolved by 홍길동12/16 14:00Cancel resolved');
  expect(textOf(STATUS)).toBe('시험손님불량 · defect resolved');
  await play([by()], [RESOLVE], { before: useEnglish(words) });
  expect(endOf(TODO)).toBe('ResolvedCancel resolved');
  await play([refuse(null, 500)], [RESOLVE], { before: useEnglish(words) });
  expect(textOf(STATUS)).toBe('Could not save.');
});

describe('불량 사진', () => {
  const PHOTO = '<a class="fdf-ph" href="/files/2" target="_blank" rel="noopener" data-foms-defect-photo data-download-url="/files/2/download"><img src="/files/2/thumb" alt=""></a>';
  /** 받아 둔 화면의 불량에는 사진이 없어 서버 조각과 같은 짜임으로 넣는다. */
  const withPhoto = (viewer?: (log: unknown[][]) => object): Partial<Scene> => ({
    before: (log) => {
      need(document, `${TODO} .fdf-by`).insertAdjacentHTML('afterbegin', PHOTO);
      if (viewer) vi.stubGlobal('GlobalImageViewer', viewer(log));
    },
  });
  const tapPhoto = click(`${TODO} [data-foms-defect-photo] img`);
  const reached = (seen: Seen): unknown => seen.log.filter(([kind]) => kind === 'reached').map(([, , stopped]) => stopped);

  it('누르면 크게 보는 창에 연다', async () => {
    const seen = await play([], [tapPhoto], withPhoto((log) => ({ open: (...all: unknown[]) => { log.push(['viewer', ...all.map((item) => plain(item))]); } })));
    expect(seen.log).toContainEqual(['viewer', [{ view_url: '/files/2', download_url: '/files/2/download', filename: '불량 사진' }], 0]);
    expect(reached(seen)).toEqual([true]);
  });

  it('크게 보는 창이 없으면 링크가 원본을 열게 둔다', async () => {
    expect(reached(await play([], [tapPhoto], withPhoto()))).toEqual([false]);
    expect(reached(await play([], [tapPhoto], withPhoto(() => ({}))))).toEqual([false]);
  });
});

it('단추가 아닌 곳을 누르면 아무 일도 하지 않는다', async () => {
  const seen = await play([], [click(`${TODO} .fdf-tag`), click(`${DONE} .fdf-ok`), click(LIST)]);
  expect(saves(seen)).toEqual([]);
  expect(seen.log.filter(([kind]) => kind === 'reached')).toEqual(Array(3).fill(['reached', 'click', false]));
});
