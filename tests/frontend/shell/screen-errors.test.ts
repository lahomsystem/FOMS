/** 화면 스크립트가 낸 오류를 서버에 알리는지. 옛 화면에는 없던 코드라 새 코드만 본다. */

import { beforeEach, expect, it, vi } from 'vitest';
import '../../../frontend/shell/screen-errors';

const sent = vi.fn<typeof fetch>();
const CHROME = 'at tap (https://foms.test/static/dist/order-edit-items.js?v=1:2:3)';
const TOLD = [{ script: 'order-edit-items', kind: 'TypeError' }];

beforeEach(() => {
  sent.mockReset().mockResolvedValue(new Response('{}'));
  vi.stubGlobal('fetch', sent);
  swap('foms:main-content-swapped');
});

const swap = (name: string) => document.dispatchEvent(new Event(name));

/** 오류가 그 길을 지나온 모습. */
function met(stack: string | undefined, error: Error = new TypeError('x is not a function')): Error {
  return Object.defineProperty(error, 'stack', { value: stack });
}

function crash(error: unknown, filename = ''): void {
  window.dispatchEvent(Object.assign(new Event('error'), { error, filename }));
}

function reject(reason: unknown): void {
  window.dispatchEvent(Object.assign(new Event('unhandledrejection'), { reason }));
}

const told = () => sent.mock.calls.map(([, options]) => JSON.parse(String(options?.body)));

it('파일 이름과 오류 종류만 보낸다', () => {
  crash(met(`TypeError: 홍길동 is not a function\n    ${CHROME}`));

  expect(sent.mock.calls).toEqual([['/api/foms/screen-error', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{"script":"order-edit-items","kind":"TypeError"}',
    keepalive: true,
  }]]);
});

it.each([
  ['크롬', `TypeError: x\n    ${CHROME}\n    at https://foms.test/erp/dashboard:10:5`],
  ['사파리와 파이어폭스', 'tap@https://foms.test/static/dist/order-edit-items.js:2:3\n@https://foms.test/erp/dashboard:10:5'],
  ['바깥 파일이 우리 파일을 거쳐 온 때', `TypeError: x\n    at e (https://cdn.test/bootstrap.js:1:1)\n    ${CHROME}`],
  ['우리 파일이 여럿일 때는 가장 안쪽', `TypeError: x\n    ${CHROME}\n    at go (https://foms.test/static/dist/frame-tail.js:1:1)`],
])('오류가 지나온 길에서 파일을 찾는다: %s', (_what, stack) => {
  crash(met(stack));

  expect(told()).toEqual(TOLD);
});

it.each([
  new TypeError('undefined is not an object'), new ReferenceError('x is not defined'), new RangeError('Invalid array length'),
  new SyntaxError('Unexpected end of JSON input'),
])('프로그램이 잘못돼 난 오류를 알린다: %s', (error) => {
  crash(met(CHROME, error));

  expect(told()).toEqual([{ script: 'order-edit-items', kind: error.name }]);
});

it('받아 주는 곳이 없는 약속의 오류도 알린다', () => {
  reject(met(CHROME));

  expect(told()).toEqual(TOLD);
});

it.each([undefined, '', 'SyntaxError: Unexpected token'])('길에 파일이 없으면 브라우저가 알려 준 파일을 본다: %s', (stack) => {
  crash(met(stack, new SyntaxError('Unexpected token')), 'https://foms.test/static/dist/order-edit-items.js?v=1');

  expect(told()).toEqual([{ script: 'order-edit-items', kind: 'SyntaxError' }]);
});

it.each([
  'Failed to fetch', 'network error', 'NetworkError when attempting to fetch resource.', 'Load failed', 'cancelled',
  'The network connection was lost.', 'The Internet connection appears to be offline.', '네트워크 연결이 유실되었습니다.',
])('인터넷이 끊겨 난 것은 알리지 않는다: %s', (message) => {
  reject(met(CHROME, new TypeError(message)));
  crash(met(CHROME, new TypeError(message)));

  expect(told()).toEqual([]);
});

it.each(['cancelled is not a function', "Cannot read properties of undefined (reading '시공비')"])(
  '인터넷 탓처럼 보여도 우리 잘못이면 알린다: %s', (message) => {
    reject(met(CHROME, new TypeError(message)));

    expect(told()).toEqual(TOLD);
  });

it('배포하는 동안 오류 화면을 JSON 으로 읽다가 난 것은 알리지 않는다', () => {
  reject(met(CHROME, new SyntaxError('Unexpected token <')));

  expect(told()).toEqual([]);
});

class Refused extends Error {}

it.each([
  ['우리 거절', new Refused('이미 처리한 주문입니다.')],
  ['그냥 오류', new Error('x')],
  ['브라우저가 거절한 것', new DOMException('x', 'AbortError')],
  ['이름이 같은 브라우저의 거절', new DOMException('x', 'SyntaxError')],
])('프로그램 탓이 아닌 오류는 알리지 않는다: %s', (_what, error) => {
  crash(met(CHROME, error));

  expect(told()).toEqual([]);
});

it.each([['글', '취소'], ['빈 것', null], ['모양만 오류인 것', { name: 'TypeError', message: 'x', stack: CHROME }]])(
  '오류가 아닌 것을 던져도 탈이 없다: %s', (_what, thrown) => {
    crash(thrown, 'https://foms.test/static/dist/order-edit-items.js');
    reject(thrown);

    expect(told()).toEqual([]);
  });

it.each([
  ['옛 스크립트', 'at f (https://foms.test/static/js/foms/erp-shell.js:1:1)'],
  ['바깥 스크립트', 'at f (https://cdn.test/dist/js/bootstrap.js:1:1)'],
  ['크롬 확장이 낀 것', `at f (chrome-extension://abc/x.js:1:1)\n${CHROME}`],
  ['사파리 확장이 낀 것', `${CHROME}\nf@safari-web-extension://abc/x.js:1:1`],
])('우리가 묶은 파일의 탓이 아니면 알리지 않는다: %s', (_what, stack) => {
  crash(met(stack));

  expect(told()).toEqual([]);
});

it('한 화면에서는 파일마다 한 번만 알린다', () => {
  for (let time = 0; time < 50; time += 1) crash(met(CHROME));
  crash(met(CHROME, new RangeError('x')));
  crash(met('at f (https://foms.test/static/dist/frame-tail.js:1:1)'));

  expect(told()).toEqual([...TOLD, { script: 'frame-tail', kind: 'TypeError' }]);
});

it.each(['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped'])('화면이 바뀌면 다시 알린다: %s', (name) => {
  crash(met(CHROME));
  swap(name);
  crash(met(CHROME));

  expect(told()).toEqual([...TOLD, ...TOLD]);
});

it('보내다 실패해도 조용히 둔다', async () => {
  const answer = Promise.reject(new TypeError('Failed to fetch'));
  const caught = vi.spyOn(answer, 'catch');
  vi.stubGlobal('fetch', () => answer);

  crash(met(CHROME));

  await expect(caught.mock.results[0]?.value).resolves.toBeUndefined();
});
