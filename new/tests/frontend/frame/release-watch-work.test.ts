/** 저장이 끝나지 않았거나 고친 칸이 남아 있으면 새로 읽지 않는다. */
import { afterAll, beforeEach, expect, test, vi } from 'vitest';
import { need } from '../support/screen';
import { clear, page, put, sameLog, useFakeClock, watchPair, type Player, type Script } from './runtime_player';

beforeEach(useFakeClock);
afterAll(clear);

const why = (player: Player): void => player.note('까닭', page.FOMS_RELEASE_WATCH.why());
const reasons = (log: unknown[][]): unknown[] => log.filter((line) => line[1] === '까닭').map((line) => line[2]);

/** 요청을 보낸 뒤 시험이 끝내 줄 때까지 기다리는 화면. */
const waiting: { done(): void; fail(): void }[] = [];

class FakeRequest extends EventTarget {
  open(...words: unknown[]): void { page.playerNow.note('엶', ...words); }

  send(body?: unknown): void {
    page.playerNow.note('보냄', body);
    if (body === '못 보냄') throw new Error('못 보냄');
  }
}

function open(html = ''): Script {
  return (player) => {
    waiting.length = 0;
    document.head.innerHTML = '<script type="text/plain" data-foms-release="R1"></script>';
    document.body.innerHTML = html;
    put(window, 'playerNow', () => player);
    put(window, 'fetch', () => baseFetch);
    function baseFetch(this: unknown, ...words: unknown[]): unknown {
      player.note('물음', words.length, this === window);
      if (words[0] === '약속 아님') return undefined;
      return new Promise((resolve, reject) => { waiting.push({ done: () => resolve('답'), fail: () => reject(new Error('끊김')) }); });
    }
    class Request extends FakeRequest {
      override open(...words: unknown[]): void { super.open(...words); }

      override send(body?: unknown): void { super.send(body); }
    }
    put(window, 'XMLHttpRequest', () => Request);
    vi.spyOn(performance, 'getEntriesByType').mockReturnValue([]);
  };
}

test.each([
  ['GET', '/a', undefined, ''],
  ['소문자 get', '/a', { method: 'get' }, ''],
  ['HEAD', '/a', { method: 'HEAD' }, ''],
  ['OPTIONS', '/a', { method: 'OPTIONS' }, ''],
  ['소문자 post', '/a', { method: 'post' }, 'saving'],
  ['DELETE', '/a', { method: 'DELETE' }, 'saving'],
  ['Request 로 보낸 PUT', { method: 'PUT' }, undefined, 'saving'],
  ['Request 보다 앞서는 방법', { method: 'PUT' }, { method: 'GET' }, ''],
  ['주소 객체', new URL('http://localhost/a'), {}, ''],
])('fetch — %s', async (_name, input, init, expected) => {
  const log = await sameLog(watchPair, open(), async (player) => {
    const call = page.fetch as (...words: unknown[]) => Promise<unknown>;
    const reply = init === undefined ? call(input) : call(input, init);
    why(player);
    waiting[0]!.done();
    player.note('받음', await reply);
    why(player);
  });
  expect(reasons(log)).toEqual([expected, '']);
});

test('겹친 저장은 모두 끝나야 하고, 실패는 부른 쪽에 그대로 알린다', async () => {
  const log = await sameLog(watchPair, open(), async (player) => {
    const call = page.fetch as (...words: unknown[]) => Promise<unknown>;
    const first = call('/a', { method: 'POST' });
    const second = call.call(undefined, '/b', { method: 'POST' });
    player.note('약속 아님', call('약속 아님', { method: 'POST' }));
    waiting[0]!.fail();
    player.note('실패', String(await first.catch((error: unknown) => error)));
    why(player);
    waiting[1]!.done();
    await second;
    why(player);
  });
  expect(reasons(log)).toEqual(['saving', '']);
});

test('XHR 로 올리는 것도 끝날 때까지 센다', async () => {
  const log = await sameLog(watchPair, open(), (player) => {
    const request = new page.XMLHttpRequest();
    const send = (method: string, body?: string): void => { request.open(method, '/a', true); request.send(body); why(player); };
    send('GET');
    send('PUT', '사진');
    player.fire(request, 'loadend');
    why(player);
    player.fire(request, 'loadend');
    send('POST', '또');
    player.fire(request, 'loadend');
    request.open('POST', '/a');
    try { request.send('못 보냄'); } catch (error) { player.note('던짐', String(error)); }
    why(player);
    player.fire(request, 'loadend');
    send('POST');
  });
  expect(reasons(log)).toEqual(['', 'saving', '', 'saving', '', 'saving']);
});

/** 칸을 고친 뒤와 되돌린 뒤의 까닭을 적는다. */
async function edit(html: string, change: (field: any) => void, back: (field: any) => void, type = 'input'): Promise<unknown[]> {
  const log = await sameLog(watchPair, open(html), (player) => {
    const field = need<HTMLInputElement>(document, '[data-field]');
    put(field, 'getClientRects', () => () => (field.dataset.field === 'closed' ? [] : [1]));
    // happy-dom 에는 처음 고른 것을 알려 주는 값이 없다.
    field.querySelectorAll('option').forEach((option) => put(option, 'defaultSelected', () => option.hasAttribute('selected')));
    for (const act of [change, back]) {
      act(field);
      player.fire(field, type);
      why(player);
    }
  });
  return reasons(log);
}

const write = (value: string) => (field: any): void => { field.value = value; };
const check = (on: boolean) => (field: any): void => { field.checked = on; };
const pick = (index: number) => (field: any): void => { field.selectedIndex = index; };
const LIST = '<option>가</option><option selected>나</option>';

test.each([
  ['글 칸', '<input data-field value="가">', write('나'), write('가'), 'unsaved'],
  ['긴 글 칸', '<textarea data-field>가</textarea>', write('나'), write('가'), 'unsaved'],
  ['찾는 칸', '<input data-field type="search">', write('나'), write(''), 'unsaved'],
  ['닫힌 창 속의 찾는 칸', '<input data-field="closed" type="search">', write('나'), write(''), ''],
  ['폼 안의 체크 칸', '<form><input data-field type="checkbox"></form>', check(true), check(false), 'unsaved'],
  ['폼 안의 하나 고르기', '<form><input data-field type="radio"></form>', check(true), check(false), 'unsaved'],
  ['폼 밖의 체크 칸', '<input data-field type="checkbox">', check(true), check(false), ''],
  ['폼 안의 색 칸', '<form><input data-field type="color" value="#000000"></form>', write('#ffffff'), write('#000000'), 'unsaved'],
  ['폼 안의 단추', '<form><input data-field type="button" value="가"></form>', write('나'), write('가'), ''],
  ['고르기 칸', `<select data-field>${LIST}</select>`, pick(0), pick(1), 'unsaved'],
  ['처음 값을 적지 않은 고르기 칸', '<select data-field><option>가</option><option>나</option></select>', pick(1), pick(0), 'unsaved'],
  ['고칠 수 없는 자리', '<div data-field></div>', () => {}, () => {}, ''],
])('고친 칸 — %s', async (_name, html, change, back, expected) => {
  expect(await edit(html, change, back)).toEqual([expected, '']);
  expect(await edit(html, change, back, 'change')).toEqual([expected, '']);
});

test('여러 개 고르는 칸과 파일 칸', async () => {
  const choose = (on: boolean) => (field: HTMLSelectElement): void => { field.options[0]!.selected = on; };
  expect(await edit(`<select data-field multiple>${LIST}</select>`, choose(true), choose(false))).toEqual(['unsaved', '']);
  const files = (count: number) => (field: any): void => { put(field, 'files', () => new Array(count).fill('사진')); };
  expect(await edit('<form><input data-field type="file"></form>', files(1), files(0))).toEqual(['unsaved', '']);
});

test('글을 바로 쓰는 자리는 한 번 고치면 화면에서 사라질 때까지 고친 칸이다', async () => {
  const log = await sameLog(watchPair, open('<div data-field></div>'), (player) => {
    const field = need(document, '[data-field]');
    put(field, 'isContentEditable', () => true);
    why(player);
    player.fire(field, 'input');
    why(player);
    field.remove();
    why(player);
    document.body.append(field);
    why(player);
  });
  expect(reasons(log)).toEqual(['', 'unsaved', '', '']);
});

test('고친 칸은 쉰 개까지 기억한다', async () => {
  const log = await sameLog(watchPair, open('<input>'.repeat(51)), (player) => {
    const fields = [...document.querySelectorAll('input')];
    for (const field of [fields[0]!, ...fields]) player.fire(field, 'input');
    fields[50]!.value = '고침';
    why(player);
    fields[49]!.value = '고침';
    why(player);
  });
  expect(reasons(log)).toEqual(['', 'unsaved']);
});

test('글 칸에 커서가 있으면 쓰는 중이다', async () => {
  const kinds = ['<input>', '<textarea></textarea>', '<select></select>', '<input type="search">', '<input type="checkbox">', '<input type="submit">', '<button></button>'];
  const log = await sameLog(watchPair, open(kinds.join('')), (player) => {
    for (const field of document.body.children) {
      (field as HTMLElement).focus();
      why(player);
    }
  });
  expect(reasons(log)).toEqual(['typing', 'typing', 'typing', 'typing', '', '', '']);
});
