import { expect, test } from 'vitest';
import type { Server } from '../../support/server';
import { cut, delayed, json, page } from '../../support/server';
import type { Watch } from '../watched';
import { onlyNew, useHandClock } from '../watched';
import { answerSheets, editButton, fakeOffcanvas, fakeShell, look, play, press, swap } from './scenes';

useHandClock();

const SAVE = 'POST /api/erp/shipment/update/1';
const NAMES = ['order_id', 'construction_time', 'drawing_managers', 'construction_workers', 'site_extra'];
type Field = HTMLInputElement;

const field = (watch: Watch, name: string): Field => watch.find<Field>(`[name=${name}]`);
const noteFields = (watch: Watch): void => watch.note('fields', NAMES.map((name) => [field(watch, name).value, field(watch, name).readOnly]));
const submit = (watch: Watch): Promise<void> => watch.step(() => {
  const event = new Event('submit', { bubbles: true, cancelable: true });
  watch.find('form[data-shipment-mobile-edit-form]').dispatchEvent(event);
  watch.note('submit', event.defaultPrevented);
});

async function openEditor(watch: Watch): Promise<void> {
  fakeOffcanvas(watch);
  await press(watch, '#row-1');
  await press(watch, '#edit');
  noteFields(watch);
}

const answering = (save: Parameters<Server['on']>[1], button = editButton()) => (server: Server): void => {
  answerSheets(server, button);
  server.on(SAVE, save);
};
const saved = (): ReturnType<typeof json> => json({ success: true });
const hidden = (watch: Watch): Promise<void> => watch.step(() => {
  const editor = watch.find('#erp-shipment-mobile-edit-sheet');
  editor.classList.remove('hiding');
  editor.dispatchEvent(new CustomEvent('hidden.bs.offcanvas', { bubbles: true }));
});
const count = (calls: unknown[][], name: string): number => calls.filter(([call]) => call === name).length;

test('고쳐서 저장하면 창이 닫힌 뒤 화면을 한 번만 다시 받는다', async () => {
  const seen = await play(async (watch) => {
    fakeShell(watch, () => Promise.resolve());
    await openEditor(watch);
    field(watch, 'construction_time').value = ' 오후 2:00 ';
    field(watch, 'drawing_managers').value = '이영희,, 홍길동, 김철수 ,';
    field(watch, 'site_extra').value = '3층\n\n승강기 없음, 주차 됨';
    await submit(watch);
    expect(count(watch.calls, 'go')).toBe(0);
    await press(watch, '#edit');
    noteFields(watch);
    watch.find('.offcanvas').classList.replace('show', 'hiding');
    await hidden(watch);
    look(watch);
    await watch.wait(1000);
  }, { answers: answering(saved) });
  expect(seen.requests[seen.requests.length - 1]?.body).toEqual({
    construction_time: '오후 2:00', drawing_managers: ['이영희', '홍길동', '김철수'],
    construction_workers: ['홍길동', '김철수'], site_extra: ['3층', '승강기 없음', '주차 됨'],
  });
  expect([count(seen.calls, 'go'), count(seen.calls, 'toast')]).toEqual([1, 1]);
});

test('창이 닫혔다는 신호가 오지 않아도 잠깐 뒤에 화면을 다시 받는다', async () => {
  const seen = await play(async (watch) => {
    fakeShell(watch, () => Promise.resolve());
    await openEditor(watch);
    await submit(watch);
    await watch.wait(700);
    expect(count(watch.calls, 'go')).toBe(0);
    await watch.wait(200);
  }, { answers: answering(saved) });
  expect([count(seen.calls, 'go'), count(seen.calls, 'toast')]).toEqual([1, 1]);
});

test('품목마다 시공자가 다른 주문은 시공자 칸을 잠그고 보내지 않는다', async () => {
  const seen = await play(async (watch) => {
    await openEditor(watch);
    expect(watch.find('[data-shipment-mobile-workers-lock]').hidden).toBe(false);
    await submit(watch);
    await hidden(watch);
  }, { answers: answering(saved, editButton('data-item-split="1"')) });
  expect(seen.requests[seen.requests.length - 1]?.body).not.toHaveProperty('construction_workers');
  expect(seen.calls[seen.calls.length - 1]).toEqual(['reload']);
});

test('값이 없는 단추로 열면 빈 칸이고, 주문 번호가 없으면 보내지 않는다', async () => {
  const seen = await play(async (watch) => {
    await openEditor(watch);
    await submit(watch);
  }, { answers: answering(saved, '<button type="button" id="edit" data-shipment-mobile-edit-trigger>출고 정보 수정</button>') });
  expect(seen.requests).toHaveLength(1);
});

test('창을 여는 도구가 아직 없으면 열지 않는다', async () => {
  await play(async (watch) => {
    await press(watch, '#row-1');
    await press(watch, '#edit');
    noteFields(watch);
    watch.find('#erp-shipment-mobile-edit-sheet').remove();
    fakeOffcanvas(watch);
    await press(watch, '#edit');
  });
});

test.each<[string, Parameters<Server['on']>[1], string]>([
  ['겹친 저장', () => json({ success: false, message: '다른 사람이 먼저 고쳤어요.', error: 'conflict' }, 409), '다른 사람이 먼저 고쳤어요.'],
  ['까닭이 든 거절', () => json({ success: false, error: '권한이 없습니다.' }), '권한이 없습니다.'],
  ['까닭 없는 거절', () => json({ success: true }, 500), '저장에 실패했습니다.'],
  ['로그인 화면', () => page(200), '저장에 실패했습니다.'],
  ['끊긴 인터넷', () => cut, 'Failed to fetch'],
])('%s이면 까닭을 보이고 창을 그대로 둔다', async (_, reply, text) => {
  let tries = 0;
  await play(async (watch) => {
    tries = 0;
    await openEditor(watch);
    await submit(watch);
    const error = watch.find('[data-shipment-mobile-edit-error]');
    expect([error.textContent, error.className]).toEqual([text, '']);
    expect(watch.find<HTMLButtonElement>('[data-shipment-mobile-edit-submit]').disabled).toBe(false);
    await submit(watch);
    await hidden(watch);
    expect(error.className).toBe('d-none');
  }, { answers: answering((sent) => { tries += 1; return tries === 1 ? reply(sent) : saved(); }) });
});

test('묶음으로 온 까닭은 그 안의 글을 보인다(옛 코드는 [object Object] 를 보였다)', async () => {
  const refusal = { success: false, error: { code: 'NO', message: '안 됩니다.' } };
  const seen = await play(async (watch) => {
    await openEditor(watch);
    await submit(watch);
    watch.note('까닭', watch.find('[data-shipment-mobile-edit-error]').textContent);
  }, { answers: answering(() => json(refusal)), run: onlyNew });
  expect(seen.calls).toContainEqual(['까닭', '안 됩니다.']);
});

test('저장하는 동안 단추를 막고, 그사이 또 보내면 두 번 간다', async () => {
  let slow = delayed();
  const seen = await play(async (watch) => {
    await openEditor(watch);
    await submit(watch);
    const button = watch.find<HTMLButtonElement>('[data-shipment-mobile-edit-submit]');
    expect([button.disabled, button.textContent]).toEqual([true, '저장 중...']);
    await press(watch, '[data-shipment-mobile-edit-submit]');
    await submit(watch);
    await watch.step(() => slow.send(saved()));
    await watch.wait(1000);
  }, { answers: (server) => {
    slow = delayed();
    const { reply } = slow;
    answering(() => reply)(server);
  } });
  expect(seen.requests).toHaveLength(3);
});

test.each<[string, boolean]>([['다른 화면으로 떠난', true], ['화면을 다시 연', false]])('저장하는 사이 %s 뒤에는 지금 화면을 바로 한 번 다시 받는다', async (_, away) => {
  let slow = delayed();
  const seen = await play(async (watch) => {
    fakeShell(watch, () => Promise.resolve());
    await openEditor(watch);
    await submit(watch);
    await watch.step(() => swap(away));
    await watch.step(() => slow.send(saved()));
    await watch.wait(1000);
  }, { answers: (server) => {
    slow = delayed();
    const { reply } = slow;
    answering(() => reply)(server);
  } });
  expect([count(seen.calls, 'go'), count(seen.calls, 'toast')]).toEqual([1, 1]);
});

test('저장한 뒤 창이 닫히기 전에 떠나도 지금 화면을 다시 받는다', async () => {
  const seen = await play(async (watch) => {
    fakeShell(watch, () => Promise.resolve());
    await openEditor(watch);
    await submit(watch);
    await watch.step(() => swap(true));
    await watch.wait(1000);
  }, { answers: answering(saved) });
  expect(count(seen.calls, 'go')).toBe(1);
});

const tellSaved = (watch: Watch): Promise<void> => watch.step(() => {
  document.dispatchEvent(new CustomEvent('foms:ship-phone-edit-saved'));
});

test('다른 곳에서 저장했다고 알려도 세부 창을 닫고 다시 받는다', async () => {
  const seen = await play(async (watch) => {
    fakeShell(watch, () => undefined);
    await press(watch, '#row-1');
    await tellSaved(watch);
    look(watch);
    expect(watch.find('[data-ship-ph]').className).toBe('');
    await watch.step(() => swap());
    await tellSaved(watch);
  });
  const here = window.location.pathname + window.location.search;
  expect(seen.calls.filter(([name]) => name === 'forget' || name === 'go').slice(0, 2)).toEqual([
    ['forget', here], ['go', here, { bypassCache: true, replaceHistory: true }],
  ]);
  expect(count(seen.calls, 'go')).toBe(2);
});

test('셸이 화면을 못 받으면 문서를 새로 연다', async () => {
  const seen = await play(async (watch) => {
    fakeShell(watch, () => Promise.reject(new Error('끊김')));
    await press(watch, '#row-1');
    await tellSaved(watch);
  });
  expect([count(seen.calls, 'reload'), count(seen.calls, 'toast')]).toEqual([1, 0]);
});
