/** 저장 · 자동 저장 · 일괄 저장이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { cut, delayed, json, page as htmlPage, type Reply } from '../support/server';
import { API } from './old-wizard';
import { done, image, look, PNG, PUT, sameSaving, SAVED, settle, sheets, text, type SaveHands } from './save-kit';

/** 서버가 줄 수 있는 저장 답. */
const REPLIES: Reply[] = [
  SAVED(), () => json({ success: true }), () => json({ success: true, data: { updated_at: null } }), () => json({ success: true, data: { updated_at: 'x', sheet_lock: { kept: [], dropped: [] } } }),
  () => json({ success: false, conflict_reason: 'stale', server_updated_by_name: '김철수', server_updated_at: '2026-03-11T11:00:00' }, 409), () => json({ conflict_reason: 'vanished' }, 409), () => htmlPage(409),
  () => json({ success: false, message: '값이 틀렸습니다.' }), () => json({ success: false, message: '값이 틀렸습니다.' }, 400), () => json({ success: false, error: '다시 로그인해 주세요.' }, 403), () => json({ error: { message: '너무 큽니다.' } }, 413),
  () => htmlPage(500), () => json({ success: true }, 201), () => json(null), () => cut,
];

function dirtyAgain(hands: SaveHands): void {
  hands.set('dirty', true);
  hands.set('userDirty', true);
}

test.each([[true], [false]])('서버가 무엇이라고 답하든 저장이 옛것과 같다(확인 창 %s)', async (answer) => {
  const seen = await sameSaving(sheets({}, { objects: [text('t'), image('p', { part: { label: '사진', src: 'user' } })] }), async (hands) => {
    const looks = [];
    for (const auto of [undefined, { auto: true }, { auto: false }, {}, { auto: 1 }, { auto: true }]) {
      for (const reply of REPLIES) {
        dirtyAgain(hands);
        hands.on(PUT, reply);
        hands.confirms.push(answer);
        looks.push(await done(hands, 'save', auto));
      }
    }
    return looks;
  });
  expect(seen.filter((one) => String(one).startsWith('["save",true')).length).toBeGreaterThan(10);
});

test('저장을 되풀이해 성공하면 멈춘 자동 저장과 부딪침 알림이 옛것처럼 풀린다', async () => {
  const clash = REPLIES[4]!;
  await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    const steps: [string, object | undefined, Reply][] = [['save', { auto: true }, clash], ['save', { auto: true }, clash], ['save', { auto: true }, SAVED()], ['save', { auto: true }, clash], ['saveAll', undefined, SAVED()], ['save', { auto: true }, clash], ['save', undefined, SAVED()], ['save', undefined, clash], ['save', { auto: true }, SAVED()]];
    for (const [name, opts, reply] of steps) {
      dirtyAgain(hands);
      hands.on(PUT, reply);
      hands.confirms.push(false);
      looks.push(await done(hands, name, ...(name === 'save' ? [opts] : [])));
    }
    return looks;
  });
});

test('저장하는 동안 또 누르거나 시트를 옮기거나 고쳐도 옛것과 같다', async () => {
  await sameSaving(sheets({}, {}), async (hands) => {
    const looks = [];
    for (const name of ['save', 'saveAll']) {
      const slow = delayed();
      hands.on(PUT, () => slow.reply);
      dirtyAgain(hands);
      void hands.call(name);
      await settle();
      looks.push(look(hands), await done(hands, 'save'), await done(hands, 'saveAll'), await done(hands, 'queueSheets', ['s1']), await done(hands, 'tickAutosave'));
      hands.call('switchSheet', hands.get<number>('current') ? 0 : 1);
      slow.send(json({ success: true, data: { updated_at: '2026-03-11T13:00:00' } }));
      await settle();
      looks.push(look(hands));
    }
    return looks;
  });
});

test('잠긴 시트를 서버가 지켰으면 그림을 굽지 않고 화면을 다시 불러온다', async () => {
  for (const [name, lock] of [['save', { kept: ['s1'] }], ['save', { dropped: ['s2'] }], ['saveAll', { kept: ['s1'], dropped: [] }]] as const) {
    await sameSaving(sheets({}), async (hands) => {
      dirtyAgain(hands);
      hands.on(PUT, () => json({ success: true, data: { updated_at: '2026-03-11T13:00:00', sheet_lock: lock } }));
      return [await done(hands, name), await done(hands, 'save')];
    });
  }
});

test('겹친 그림은 저장하기 전에 새 id 로 가른다', async () => {
  const seen = await sameSaving(sheets({}, {}), async (hands) => {
    hands.state.sheets[1]!.objects.push(structuredClone(hands.state.sheets[0]!.objects[0]!));
    hands.call('switchSheet', 1);
    return [await done(hands, 'save', { auto: true }), hands.state.sheets.map((sheet) => sheet.objects.map((one) => one.id))];
  });
  expect(new Set(JSON.parse(seen[1] as string).flat()).size).toBe(3);
});

test('적던 글을 마치고 저장한다. 자동 저장은 적는 칸을 건드리지 않는다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    for (const [name, ...args] of [['tickAutosave'], ['save', { auto: true }], ['save'], ['saveAll']] as [string, ...unknown[]][]) {
      hands.call('createTextAt', 300, 400);
      hands.get<HTMLElement>('editingTextarea').textContent = '적는 중';
      const cell = document.querySelector<HTMLElement>('[data-dws-form-key="address"]')!;
      cell.focus();
      looks.push(await done(hands, name, ...args), document.activeElement === cell, hands.get('editingTextarea') === null);
    }
    return looks;
  });
});

test('글을 적던 채로 눌러도 다 적힌 글이 저장되고, 자동 저장은 적는 동안 쉰다', async () => {
  const seen = await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    for (const name of ['tickAutosave', 'save', 'saveAll']) {
      hands.call('createTextAt', 300, 400);
      hands.get<HTMLElement>('editingTextarea').textContent = `적는 중 ${name}`;
      dirtyAgain(hands);
      looks.push(await done(hands, name));
    }
    return looks;
  });
  expect(seen.map((one) => /PUT.*?적는 중 (save|saveAll)\b/.test(String(one)))).toEqual([false, true, true]);
});

test('저장하면 이 브라우저에 남긴 것을 지우고 전달본 표시를 새로 맞추며, 보던 크기로 돌아온다', async () => {
  const pending = [{ sheet_id: 's1', key: 'k', sheet_name: '시트 1', at: '2026-03-11 12:00' }];
  await sameSaving(sheets({}, {}), async (hands) => {
    hands.on(`GET ${API}/pending`, () => json({ success: true, data: { pending } }));
    await done(hands, 'refreshPending');
    const looks = [];
    for (const [index, name] of ['save', 'saveAll', 'save'].entries()) {
      hands.call('setZoom', 0.5);
      hands.state.sheets[0]!.form.page_no = String(index + 5);
      hands.call('markDirty');
      vi.advanceTimersByTime(3000);
      looks.push(look(hands), await done(hands, name));
      hands.call('syncSheetSaveUi');
      looks.push(look(hands));
    }
    return looks;
  });
});

const press = { clientX: 300, clientY: 300, pointerType: 'mouse', pointerId: 1, buttons: 1, preventDefault: () => undefined };

test('자동 저장은 옛것과 같은 때에만 나간다', async () => {
  const seen = await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    const flags = ['userDirty', 'dirty', 'autosaveSuspended', 'dragActive'];
    for (let bits = 0; bits < 16; bits += 1) {
      flags.forEach((name, at) => { hands.set(name, Boolean(bits & (1 << at))); });
      looks.push(await done(hands, 'tickAutosave'));
    }
    const ready = (): void => { flags.forEach((name, at) => { hands.set(name, at < 2); }); };
    ready();
    hands.call('stopAutosave', '멈춤');
    looks.push(await done(hands, 'tickAutosave'));
    hands.call('resumeAutosave');
    hands.call('setAnnoMode', 'rect');
    hands.call('startDrawShape', { evt: press });
    ready();
    looks.push(await done(hands, 'tickAutosave'));
    window.dispatchEvent(new MouseEvent('mouseup', press));
    hands.call('setAnnoMode', 'pen');
    looks.push(await done(hands, 'tickAutosave'));
    hands.call('onStagePointerDown', { evt: press });
    ready();
    looks.push(await done(hands, 'tickAutosave'));
    window.dispatchEvent(new PointerEvent('pointerup', press));
    ready();
    looks.push(await done(hands, 'tickAutosave'));
    hands.state.sheets = [];
    ready();
    return [...looks, await done(hands, 'tickAutosave'), await done(hands, 'save'), await done(hands, 'save', { auto: true }), await done(hands, 'saveAll')];
  });
  const sent = seen.map((one) => String(one).includes('PUT'));
  expect(sent.slice(0, 16).filter(Boolean)).toHaveLength(1);
  expect(sent.slice(16, 21)).toEqual([false, false, true, false, true]);
});

test('볼 수만 있으면 아무것도 저장하지 않는다', async () => {
  const options = sheets({});
  options.loaded!.can_save = false;
  await sameSaving(options, async (hands) => {
    dirtyAgain(hands);
    return [await done(hands, 'save'), await done(hands, 'save', { auto: true }), await done(hands, 'saveAll'), await done(hands, 'queueSheets', ['s1']), await done(hands, 'tickAutosave')];
  });
});

const REFUSED: Reply = () => json({ success: false, message: '파일이 없습니다.' }, 400);

test('그림을 전달 대기함에 넣지 못했을 때도 옛것과 같다', async () => {
  const pngs: Reply[] = [() => json({ success: true, data: { ok: true } }), REFUSED, () => json({ success: true }), () => json({ success: true, data: { ok: true } }, 201), () => htmlPage(500), () => cut];
  await sameSaving(sheets({ name: '거실' }, { name: 'a/b:c*"<>|\nd\re' }, { name: '빈 시트', objects: [] }), async (hands) => {
    const looks = [];
    for (const [index, png] of pngs.entries()) {
      hands.on(PNG, png);
      hands.call('switchSheet', index % 3);
      looks.push(await done(hands, 'save'), await done(hands, 'saveAll'), await done(hands, 'queueSheets', ['s2', 's9']));
      document.querySelectorAll<HTMLElement>('.dws-toast-retry').forEach((retry) => { retry.click(); });
      await settle();
      looks.push(look(hands));
    }
    return looks;
  });
});

test('일괄 저장은 한 시트가 실패해도 나머지를 넣고 보던 시트로 돌아온다', async () => {
  const seen = await sameSaving(sheets({}, {}, {}, { objects: [text('m', { text: '[SR]' })] }), async (hands) => {
    let count = 0;
    hands.on(PNG, (sent) => { count += 1; return count % 3 === 2 ? REFUSED(sent) : json({ success: true, data: { ok: true } }); });
    hands.call('switchSheet', 2);
    const first = await done(hands, 'saveAll');
    hands.state.sheets.forEach((sheet) => { sheet.objects = []; });
    return [first, await done(hands, 'saveAll'), await done(hands, 'queueSheets', []), await done(hands, 'queueSheets', null), await done(hands, 'queueSheets', ['없음'])];
  });
  expect(String(seen[0])).toContain('"ok":2');
});

test('일괄 저장이 거절당하거나 끊기면 옛것처럼 알리고, 다시 시도가 된다', async () => {
  await sameSaving(sheets({}, {}), async (hands) => {
    const looks = [];
    for (const reply of REPLIES) {
      dirtyAgain(hands);
      hands.on(PUT, reply);
      looks.push(await done(hands, 'saveAll'));
      hands.on(PUT, SAVED('2026-03-11T15:00:00'));
      document.querySelectorAll<HTMLElement>('.dws-toast-retry').forEach((retry) => { retry.click(); });
      await settle();
      looks.push(look(hands));
    }
    return looks;
  });
});

test('뜨지 않는 그림이 있으면 4초를 기다린 뒤 그대로 굽는다', async () => {
  await sameSaving(sheets({}, {}), async (hands) => {
    const looks = [await done(hands, 'saveAll')];
    for (const ms of [3400, 200, 300, 4000]) {
      for (let passed = 0; passed < ms; passed += 20) vi.advanceTimersByTime(20);
      await settle();
      looks.push([look(hands)]);
    }
    return looks;
  }, (page) => { page.brush.broken = (src) => src.includes('i2'); });
});

test('저장 뒤 검수 메모와 전달 대기함 목록이 옛것과 같다', async () => {
  const options = sheets({ form: { product_name: '붙박이장', site_spec: '' }, objects: [image('a', { x: 1400, w: 300 }), text('b', { text: '[DOOR]\n600*2100' })] }, {});
  await sameSaving(options, async (hands) => {
    hands.on(`GET ${API}/pending`, () => json({ success: true, data: { pending: [{ sheet_id: 's1', key: 'k', sheet_name: '시트 1', at: '2026-03-11 12:00' }] } }));
    return [await done(hands, 'save'), await done(hands, 'saveAll'), await done(hands, 'save', { auto: true })];
  });
});
