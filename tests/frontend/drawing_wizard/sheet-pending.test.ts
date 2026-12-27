/** 전달 대기함 목록 · 지우기 · 넣은 뒤 고쳤는지 가리기가 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import { cut, delayed, json, page as htmlPage, type Reply } from '../support/server';
import { mixer } from './mixed-values';
import { API } from './old-wizard';
import { done, look, sameSaving, settle, sheets, type SaveHands } from './save-kit';

const LIST = `GET ${API}/pending`;
const listed = (pending: unknown, status = 200): Reply => () => json({ success: true, data: { pending } }, status);
const items = (): HTMLElement[] => [...document.querySelectorAll<HTMLElement>('.dws-pending-item')];
const press = (target: Element | null | undefined): unknown => target?.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
/** 전달본에 관한 것 모두. 지운 뒤에는 되돌리기 알림도 본다. */
function known(hands: SaveHands): unknown[] {
  const state = [null, undefined, {}, { id: '없는 것' }, ...hands.state.sheets].map((sheet) => hands.call('queuedStateOf', sheet));
  return [look(hands), state, hands.get('pendingKnown'), hands.get('pendingNames'), document.getElementById('dws-btn-delete-saved')?.outerHTML, document.getElementById('dws-lightbox')?.outerHTML];
}

test('목록이 무엇이든 그린 것과 저장 상태가 옛것과 같다', async () => {
  const mix = mixer(29);
  const turns = Array.from({ length: 60 }, () => ({ reload: mix.pick([0, 0, 1]), color: mix.pick(['', '', '흰색']), list: mix.many(4, () => mix.pick([1, 1, 1, 1, 1, 0]) && {
    ...mix.build({ sheet_id: ['s1', 's2', 's9', ''], sheet_name: ['거실', ' 안방 ', '<i>', '', null, 5], filename: ['a.png', ''], at: ['2026-03-11 09:10', '2026-03-01 08:00', '', null, 7], sig: ['v2:abc', 'v1:abc', '', null, '지금', 3] }), key: mix.pick(['k1', 'k/2 가.png', 'k1', '']),
  }) }));
  const seen = await sameSaving(sheets({}, {}), async (hands) => {
    const looks = [known(hands)];
    for (const { list, reload, color } of turns) {
      hands.on(LIST, listed(list));
      if (reload) hands.call('rememberLoadedSheets');
      hands.state.sheets[0]!.form.color = color;
      looks.push([await done(hands, 'refreshPending'), known(hands)]);
      hands.call('switchSheet', hands.get<number>('current') ? 0 : 1);
      looks.push(known(hands));
    }
    return looks;
  });
  expect(seen.some((one) => String(one).includes('전달본 예전 것'))).toBe(true);
});

test('목록을 읽지 못하면 알던 것을 그대로 둔다', async () => {
  const bad: Reply[] = [() => cut, () => htmlPage(502), () => json(null), () => json({ success: false, data: { pending: [] } }), () => json({ success: true, data: null }), listed('글'), listed(null), listed([], 201), listed([], 500)];
  await sameSaving(sheets({}), async (hands) => {
    const looks: unknown[] = [];
    for (const start of [null, listed([{ sheet_id: 's1', key: 'k1', sheet_name: '거실', at: '2026-03-11 09:10' }])]) {
      if (start) { hands.on(LIST, start); looks.push(await done(hands, 'refreshPending')); }
      for (const reply of bad) { hands.on(LIST, reply); looks.push([await done(hands, 'refreshPending'), known(hands)]); }
    }
    return looks;
  }, (page) => { page.server.on(LIST, () => cut); });
});

test('넣은 뒤 고치면 예전 것이라고 하고, 되돌리면 다시 새것이라고 한다', async () => {
  const seen = await sameSaving(sheets({ name: '거실' }, {}), async (hands) => {
    const looks = [known(hands)];
    hands.on(LIST, () => cut);
    hands.call('noteQueued', null, 'x');
    hands.call('noteQueued', { name: '이름만' }, 'x');
    hands.call('noteQueued', hands.state.sheets[1], '');
    looks.push(known(hands));
    looks.push(await done(hands, 'save'));
    const steps: ((sheet: { name: string; form: { color?: string } }) => void)[] = [(sheet) => { sheet.form.color = '흰색'; }, (sheet) => { sheet.form.color = ''; }, (sheet) => { sheet.name = '새 이름'; }];
    for (const change of steps) {
      change(hands.state.sheets[0]!);
      hands.call('syncSheetSaveUi');
      looks.push(known(hands));
    }
    hands.call('rememberLoadedSheets');
    hands.call('syncSheetSaveUi');
    return [...looks, known(hands)];
  });
  expect(seen.some((one) => String(one).includes('예전 것'))).toBe(true);
});

const TWO = [{ sheet_id: 's1', key: 'k1', sheet_name: '거실', at: '2026-03-11 09:10' }, { sheet_id: 's9', key: 'k9', sheet_name: '지운 시트', at: '' }, { key: 'k0' }];

test.each([[1], [3]])('왼쪽 목록에서 지우면 시트도 함께 지운다(시트 %i장)', async (count) => {
  const replies: Reply[] = [() => json({ success: false, message: '막혔습니다.' }), () => json({ error: '로그인' }, 403), () => htmlPage(500), () => json({ success: true }, 201), () => cut, () => json({ success: true })];
  await sameSaving(sheets(...Array.from({ length: count }, () => ({}))), async (hands) => {
    const looks: unknown[] = [];
    for (const at of [1, 2, 0]) {
      for (const reply of replies) {
        for (const id of ['s1', 's9']) hands.on(`DELETE ${API}/pending/${id}`, reply);
        hands.on(LIST, () => cut);   // 지운 뒤 목록을 다시 읽지 못해도 바로 '없음'이 되는지 본다
        hands.confirms.push(false);
        press(items()[at]?.querySelector('.dws-pending-del'));
        await settle();
        const asked = known(hands);
        press(items()[at]?.querySelector('.dws-pending-del'));
        await settle();
        looks.push(asked, known(hands));
      }
    }
    return looks;
  }, (page) => { page.server.on(LIST, listed(TWO)); });
});

test('도면 위의 단추로 지우면 전달본만 지우고, 넣은 때의 지문도 잊는다', async () => {
  await sameSaving(sheets({}, {}), async (hands) => {
    hands.on(LIST, listed(TWO));
    hands.on(`DELETE ${API}/pending/s1`, () => json({ success: true }));
    const looks: unknown[] = [await done(hands, 'save'), hands.call('confirmDeleteQueued', '거실'), hands.call('confirmDeleteQueued', '')];
    hands.state.sheets[0]!.form.color = '흰색';
    const slow = delayed();
    hands.on(LIST, () => slow.reply);
    for (const [id, options] of [[undefined, undefined], ['', { withSheet: true }], ['s1', undefined]] as const) { hands.call('deletePending', id, options); await settle(); looks.push(known(hands)); }
    slow.send(json({ success: true, data: { pending: TWO } }));
    await settle();
    looks.push(known(hands));
    hands.on(LIST, listed([]));
    hands.call('deletePending', 's1', {});
    await settle();
    return [...looks, known(hands)];
  });
});

test('그림을 누르면 크게 보이고, 목록은 접고 편다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    press(items()[1]);
    const looks = [known(hands)];
    for (let turn = 0; turn < 3; turn += 1) { hands.call('togglePending'); looks.push(known(hands)); }
    document.getElementById('dws-pending-toggle')!.remove();
    return looks;
  }, (page) => { page.server.on(LIST, listed(TWO)); });
});

test('열람 전용이면 목록은 보여도 전달본 지우기 단추는 없다', async () => {
  const seen = await sameSaving({ loaded: { ...sheets({}).loaded, can_save: false } }, (hands) => Promise.resolve(known(hands)), (page) => { page.server.on(LIST, listed(TWO)); });
  expect(String(seen[0])).toContain('저장된 도면 3');
});

test('목록 자리가 없는 화면에서는 묻지도 않는다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    hands.call('togglePending');
    return [await done(hands, 'refreshPending'), known(hands)];
  }, () => { ['dws-pending', 'dws-btn-delete-saved', 'dws-empty', 'dws-save-status'].forEach((id) => { document.getElementById(id)?.remove(); }); });
});
