/** 도면을 불러와 펼치는 일이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import type { LoadedWizard } from '../../../frontend/drawing_wizard/core/types';
import { cut, delayed, json, page as htmlPage, type Reply } from '../support/server';
import { mixer, type Mixer } from './mixed-values';
import { API } from './old-wizard';
import { done, image, look, settle, sameSaving, sheets, text } from './save-kit';

const GET = `GET ${API}`;
const PRODUCTS = [{ index: 0, name: '붙박이장', spec: 'W2400', price: 100 }, { index: 1, name: '신발장', spec: '', price: null }, { index: 2, name: '주방', spec: '', price: 5 }];

function sheet(mix: Mixer, index: number): object {
  const form = { bom_row: '1', ...mix.build({ page_no: ['', '1', '-', ' - ', '2', ' 1 ', null, '가', 1], drew: ['HONG', '', 'KIM', null] }) };
  return {
    id: mix.pick([`s${index}`, `s${index}`, 's0']), name: mix.pick(['거실', '', '안방']), presets_seeded: true, ...(mix.pick([1, 1, 1, 0]) ? { form } : {}),
    objects: mix.many(3, () => mix.pick(['a', 'b', 'c', 'd'])).map((id) => (mix.pick([true, false]) ? image(id) : text(id))),
    ...mix.build({ product_index: [0, 1, 2, null, '1', 7], review: [{ off: ['가'] }] }),
  };
}

function loaded(mix: Mixer): object {
  const saved = mix.pick([null, { sheets: null, updated_at: '2026-03-01T01:00:00' }, { v: 1, sheets: [], updated_at: mix.pick(['2026-03-01T01:00:00', null]) }, 0, 0, 0, 0, 0]);
  return {
    state: saved === 0 ? { v: 1, updated_at: mix.pick(['2026-03-02T02:00:00', null, undefined]), sheets: Array.from({ length: 1 + mix.pick([0, 1, 2]) }, (_, index) => sheet(mix, index)) } : saved,
    can_save: mix.pick([true, true, true, false, 1, undefined]), products: mix.pick([PRODUCTS, PRODUCTS.slice(0, 1), [], null, undefined]),
    ...mix.build({
      customer_name: ['CLAUDE-TEST-홍길동', '', null], drew_assignee_en: ['HONG', '', null], defaults: [{ drew: 'KIM', logo: 'x' }, null], logo_options: [[{ key: 'orderer:3', name: '가나', src: '/logo.png' }], '글', null],
      measure_photos: [[{ key: 'm1', filename: 'a.jpg', item_index: 0, thumb_url: '/m1.png' }], null],
    }),
  };
}

test.each(['v1', 'v2'] as const)('%s 에서 무엇이 저장돼 있든 펼친 화면이 옛것과 같다', async (ui) => {
  const mix = mixer(11), many = Array.from({ length: 90 }, () => loaded(mix));
  const seen = await sameSaving({ ui }, async (hands) => {
    const looks = [];
    for (const data of many) {
      hands.on(GET, () => json({ success: true, data }));
      looks.push(await done(hands, 'load'));
    }
    return looks;
  });
  expect(seen.filter((one) => String(one).includes('같은 그림이 두 시트에')).length).toBeGreaterThan(5);
});

test('불러오지 못하면 옛것처럼 까닭을 알리고 저장을 막는다', async () => {
  const good = { state: { v: 1, sheets: [{ id: 's1', name: '첫째', objects: [image('a')] }] }, can_save: true } as Partial<LoadedWizard>;
  const replies: Reply[] = [
    () => json({ success: false, message: '주문이 없습니다.' }), () => json({ success: false, error: { message: '막혔습니다.' } }, 403), () => json({ success: true, data: null }),
    () => json({ success: true, data: good }, 500), () => json({ success: true, data: good }, 201), () => json(null), () => htmlPage(502), () => cut, () => json({ success: true, data: { ...good, state: { sheets: 5 } } }), () => json({ success: true, data: good }),
  ];
  await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    for (const reply of replies) {
      hands.on(GET, reply);
      looks.push(await done(hands, 'load'), await done(hands, 'save'), await done(hands, 'save', { auto: true }), await done(hands, 'saveAll'));
    }
    return looks;
  });
});

test('불러오는 동안에는 저장하지 않고, 다 그린 뒤에 화면에 알린다', async () => {
  await sameSaving(sheets({}, {}), async (hands) => {
    const slow = delayed();
    hands.on(GET, () => slow.reply);
    const before = [await done(hands, 'load'), await done(hands, 'save'), await done(hands, 'save', { auto: true }), await done(hands, 'saveAll')];
    slow.send(json({ success: true, data: { state: null, can_save: true } }));
    await settle();
    return [...before, look(hands), await done(hands, 'save'), await done(hands, 'save', { auto: true }), await done(hands, 'saveAll')];
  });
});

test('이 브라우저에 남긴 것과 전달본이 있을 때도 옛것과 같다', async () => {
  const pending = [{ sheet_id: 's1', key: 'k1', sheet_name: '시트 1', at: '2026-03-10 10:00' }];
  const options = sheets({ product_index: 0, form: { page_no: '1', drew: 'KIM' } }, { product_index: 1 });
  options.loaded!.drew_assignee_en = 'HONG';
  await sameSaving(options, async (hands) => {
    const looks = [look(hands)];
    hands.set('dirty', true);
    hands.set('userDirty', true);
    hands.set('autosaveSuspended', true);
    hands.set('selectedIds', ['i1']);
    hands.set('selected', 'i1');
    hands.set('current', 1);
    hands.call('stopAutosave', '멈춤');
    looks.push(look(hands), exact(await done(hands, 'load')));
    return looks;
  }, (page) => {
    localStorage.setItem('dws-backup:1', JSON.stringify({ ts: Date.now(), sheets: [{ id: 's1', name: '적다 만 것', objects: [] }] }));
    page.server.on(`GET ${API}/pending`, () => json({ success: true, data: { pending } }));
  });
});

test('다시 불러오면 지운 시트의 되돌리기가 사라지고, 전달본과 견줄 지문을 새로 잰다', async () => {
  const pending = [{ sheet_id: 's1', key: 'k1', sheet_name: '시트 1', at: '2026-03-10 10:00' }];
  const seen = await sameSaving(sheets({}, {}), async (hands) => {
    const looks = [];
    hands.get<Record<string, unknown[]>>('coreHandlers').loaded = [(data: unknown) => { hands.diary.push(`다 불러옴 ${String(data)}`); }];
    hands.call('deleteSheet', 1);
    await settle();
    looks.push(look(hands));
    looks.push(await done(hands, 'load'));
    vi.advanceTimersByTime(300);
    looks.push(look(hands));
    Object.assign(hands.state.sheets[0]!, { 저장하지_않는_칸: 1 });   // 지문은 저장되는 모양으로만 잰다
    looks.push(await done(hands, 'save'));
    hands.on(GET, () => json({ success: true, data: { can_save: true, state: { v: 1, sheets: [{ id: 's1', name: '다른 창에서 고친 것', form: { page_no: '5' }, objects: [image('b')] }] } } }));
    looks.push(await done(hands, 'load'));
    hands.state.sheets[0]!.form.page_no = '7';
    hands.call('markDirty');
    hands.call('syncSheetSaveUi');
    return [...looks, look(hands)];
  }, (page) => { page.server.on(`GET ${API}/pending`, () => json({ success: true, data: { pending } })); });
  expect(String(seen[1])).toContain('다 불러옴 undefined');
});

const exact = (value: unknown): string => JSON.stringify(value);

test('남이 먼저 저장했을 때 묻는 글과 고른 뒤의 일이 옛것과 같다', async () => {
  const conflicts = [null, undefined, {}, { conflict_reason: 'stale', server_updated_by_name: '홍길동', server_updated_at: '2026-03-11T10:00:00' }, { conflict_reason: 'vanished' }, { conflict_reason: 'vanished', server_updated_at: '2026-03-11T10:00:00' }, { conflict_reason: 'stale', server_updated_at: null }];
  await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    for (const answer of [false, true]) {
      for (const conflict of conflicts) {
        hands.set('baseUpdatedAt', '2026-03-10T09:00:00');
        hands.confirms.push(answer);
        looks.push(await done(hands, 'handleConflict', conflict));
      }
    }
    return looks;
  });
});
