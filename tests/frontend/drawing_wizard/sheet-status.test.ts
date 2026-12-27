/** 알림 · 실패한 까닭 · 저장 상태 · 이 브라우저에 남기기 · 나가기 · 검수 메모가 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { cut } from '../support/server';
import { mixer } from './mixed-values';
import { API } from './old-wizard';
import { done, image, look, sameSaving, settle, sheets, text, type SaveHands } from './save-kit';

const press = (target: Element | null | undefined): unknown => target?.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
const BACKUP = 'dws-backup:1';

test('알림은 글 · 모양 · 떠 있는 때가 같고, 오류 알림의 단추가 눌린다', async () => {
  const mix = mixer(41);
  const steps = Array.from({ length: 250 }, () => ({ what: mix.pick(['말', '말', '말', '말', '×', '다시', '시간']), at: mix.pick([0, 1, 2]), wait: mix.pick([100, 300, 4000, 13000]),
    say: mix.pick(['저장', '가'.repeat(120), '', null, undefined, 0, 7, '<b>']), options: mix.pick([undefined, null, {}, { key: 'k' }, { error: true }, { error: true, retry: 1 }, { error: true, retry: 0, key: 'k' }]) }));
  const seen = await sameSaving(sheets({}), async (hands) => {
    const looks: unknown[] = [];
    for (const { what, at, wait, say, options } of steps) {
      const retry = options && 'retry' in options ? { retry: () => { hands.diary.push(`다시 ${options.retry}`); } } : {};
      const gone = document.querySelectorAll('.dws-toast-error')[at];
      if (what === '말') { const made = hands.call<HTMLElement | undefined>('toast', say, options && { ...options, ...retry }); looks.push(made?.outerHTML); }
      else if (what === '×') { press(gone?.querySelector('.dws-toast-close')); press(gone?.querySelector('.dws-toast-close')); }   // 사라지는 중에 또 누른다
      else if (what === '다시') press(gone?.querySelector('.dws-toast-retry'));
      else vi.advanceTimersByTime(wait);
      looks.push(look(hands));
    }
    return looks;
  });
  expect(seen.some((one) => String(one).includes('다시 1'))).toBe(true);
});

test('실패한 까닭을 상태 번호와 서버의 글로 말한다', async () => {
  const answers = [undefined, null, {}, { message: '글' }, { error: '글' }, { message: '앞', error: '뒤' }, { message: '', error: { message: '안쪽' } }, { error: { code: 'X' } }, { message: { message: '속' } }, { error: { message: '' } }, { error: ['목록'] }, { error: null }];
  const replies = [null, undefined, ...[0, 200, 400, 401, 403, 404, 409, 413, 499, 500, 503].flatMap((status) => answers.map((data) => ({ status, data })))];
  const seen = await sameSaving(sheets({}), (hands) => Promise.resolve(replies.flatMap((reply) => [
    hands.call('failureText', '저장 실패', reply), hands.call('serverErrorText', reply, '모름'), hands.call('serverErrorText', reply, ''),
  ])));
  expect(seen).toContain('"저장 실패 — 서버 오류입니다(500). 잠시 후 다시 시도하세요. (안쪽)"');
});

test('저장할 권한과 고친 것에 따라 단추 · 띠 · 저장 상태가 바뀐다', async () => {
  for (const canSave of [true, false]) {
    await sameSaving({ loaded: { ...sheets({}).loaded, can_save: canSave } }, async (hands) => {
      const looks: unknown[] = [[...document.querySelectorAll('.dws-edit-ctl, #dws-file-input')].map((one) => [one.id, one.className, (one as HTMLButtonElement).disabled])];
      for (const [name, value] of [['stopAutosave', '까닭'], ['stopAutosave', ''], ['resumeAutosave'], ['resumeAutosave'], ['markDirty'], ['stopAutosave', undefined], ['updateSaveState'], ['resumeAutosave'], ['applyPermissions']] as const) {
        hands.call(name, value);
        looks.push(look(hands));
      }
      hands.set('dirty', false);
      hands.set('autosaveSuspended', true);
      hands.call('updateSaveState');
      looks.push(look(hands));
      hands.set('dirty', true);
      hands.call('updateSaveState');
      looks.push(look(hands));
      hands.set('dirty', false);
      hands.on(`GET ${API}`, () => cut);   // 시트가 있는데 다시 불러오지 못하면 서버에 있다고 말하지 않는다
      looks.push(await done(hands, 'load'));
      hands.call('updateSaveState');
      return [...looks, look(hands)];
    });
  }
});

test('고친 것을 2초 뒤 이 브라우저에 남기고, 지우라면 지운다', async () => {
  for (const canSave of [true, false]) {
    const seen = await sameSaving({ loaded: { ...sheets({}).loaded, can_save: canSave } }, async (hands) => {
      const looks: unknown[] = [];
      const wait = (time: number): void => { vi.advanceTimersByTime(time); looks.push([localStorage.getItem(BACKUP), look(hands)]); };
      hands.call('markDirty');
      wait(1500);
      hands.state.sheets[0]!.name = '고친 이름';
      hands.call('markDirty');
      wait(1500);
      wait(500);
      hands.call('markDirty');
      hands.call('clearBackup');
      wait(5000);
      hands.call('markDirty');
      hands.set('dirty', false);   // 그 사이 저장됐다
      wait(2500);
      hands.state.sheets[0]!.name = '가'.repeat(4 * 1024 * 1024);
      hands.call('markDirty');
      vi.advanceTimersByTime(2500);
      looks.push(localStorage.getItem(BACKUP));
      hands.state.sheets[0]!.name = '거실';
      vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('가득 참'); });
      vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { throw new Error('막힘'); });
      hands.call('markDirty');
      wait(2500);
      hands.call('clearBackup');
      return [...looks, look(hands)];
    });
    expect(seen.some((one) => String(one).includes('고친 이름'))).toBe(true);
  }
});

test('남긴 것을 되살리거나 버린다', async () => {
  const TS = Date.parse('2026-03-09T00:05:00Z');
  const saved = [
    null, '', '{', 'null', '5', '{"sheets":[]}', '{"sheets":7}', { sheets: [{ id: 's1' }] }, { ts: 0, sheets: [{}] },
    { ts: TS, base_updated_at: 'x', sheets: [{ id: 'b1', name: '적던 것', form: { color: '흰색' }, objects: [image('z'), { type: '모름' }] }, { id: 'b2' }] },
  ];
  for (const canSave of [true, false]) {
    const seen = await sameSaving({ loaded: { ...sheets({}, {}).loaded, can_save: canSave } }, async (hands) => {
      const looks: unknown[] = [], act = (name: string): void => { hands.call(name); looks.push([name, look(hands), localStorage.getItem(BACKUP), hands.get('sheetHistories')]); };
      localStorage.setItem(BACKUP, JSON.stringify({ sheets: hands.state.sheets }));
      act('offerBackupRestore');
      for (const one of saved) {
        for (const after of ['restoreBackup', 'discardBackup']) {
          if (one === null) localStorage.removeItem(BACKUP); else localStorage.setItem(BACKUP, typeof one === 'string' ? one : JSON.stringify(one));
          hands.call('switchSheet', 1);
          act('offerBackupRestore');
          act(after);
          vi.advanceTimersByTime(2000);   // 다 합쳐 45초를 넘기면 옛것만 자동 저장이 돈다. 새것은 그 시계를 아직 켜지 않는다
        }
      }
      return looks;
    });
    if (canSave) expect(seen.some((one) => String(one).includes('3/9 '))).toBe(true);
  }
});

test('나갈 때 저장하지 않은 것이 있으면 묻는다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    const went: string[] = [], looks: unknown[] = [];
    vi.stubGlobal('location', { get href() { return ''; }, set href(url: string) { went.push(url); }, reload: () => { went.push('다시 불러옴'); } });
    for (const [dirty, answer] of [[true, false], [true, true], [false, true]] as const) {
      hands.set('dirty', dirty);
      hands.confirms.push(...(dirty ? [answer] : []));
      hands.call('exitWizard');
      looks.push(went.splice(0), hands.get('leaving'), look(hands));
    }
    for (const report of [null, undefined, {}, { kept: [], dropped: [] }, { kept: [1] }, { dropped: [1] }]) {
      hands.set('dirty', true);
      hands.set('userDirty', true);
      looks.push(hands.call('reloadIfSheetsLocked', report), look(hands));
      vi.advanceTimersByTime(2499);
      looks.push(went.splice(0));
      vi.advanceTimersByTime(1);
      looks.push(went.splice(0));
    }
    vi.unstubAllGlobals();
    return looks;
  });
});

/** 자재표 계산 칸은 다른 시험이 본다. 여기서는 언제 여닫는지만 적는다. */
async function watchCalc(hands: SaveHands): Promise<void> {
  const panel = (Reflect.get(window, 'FomsBomPanel') ?? await import('../../../frontend/drawing_wizard/bom/panel')) as { toggle(): void };
  vi.spyOn(panel, 'toggle').mockImplementation(() => { hands.diary.push('계산 칸을 연다'); document.getElementById('dws-calc')!.hidden = false; });
}

const CROWDED = [image('a', { x: 5, part: { label: '미분류', src: 'ai' } }), image('b', { x: 1300, w: 300, rotation: 30 }), image('c', { y: 950, h: 200, part: { label: '정면·도어', src: 'user' } }), text('t', { text: '[SR]\n100*200*1\n[DOOR]\n1' })];

test('검수 메모의 [보기]와 [끄기]가 옛것과 같다', async () => {
  const shown = new Set<string>();
  const options = sheets({ form: { customer_name: '홍길동' }, objects: CROWDED }, { objects: CROWDED.map((one) => ({ ...one, id: `${(one as { id: string }).id}2` })) }, { objects: [text('n', { text: '메모' })] });
  options.loaded!.defaults = { customer_name: '김철수', phone: '000', address: '주소' };
  const seen = await sameSaving(options, async (hands) => {
    await watchCalc(hands);
    const groups = hands.call<{ sheetId: string; memos: { rule: string; keys: string[] }[] }[]>('reviewSheets', [null, ...hands.state.sheets, undefined]);
    groups.forEach((group) => group.memos.forEach((memo) => shown.add(memo.rule)));
    const looks: unknown[] = [JSON.stringify(groups), hands.call('reviewSheets', null), look(hands)];
    hands.call('showReview', null);
    hands.call('showReview', groups);
    looks.push(look(hands));
    const extra = [{ rule: 'bom', keys: ['x'], text: '자재표', ids: [], field: null }, { rule: 'bom', keys: ['x2'], text: '이미 열린 자재표', ids: [], field: null }, { rule: 'form', keys: ['y'], text: '머리칸', ids: [], field: 'phone' }, { rule: 'form', keys: ['z'], text: '없는 칸', ids: [], field: 'v2_ai' }, { rule: 'other', keys: ['w'], text: '사라진 그림', ids: ['없음'], field: null }];
    hands.call('showReview', [...groups, { sheetId: 's3', sheetName: '셋째', memos: extra }, { sheetId: '없음', memos: extra }]);
    const count = document.querySelectorAll('.dws-review-card .dws-review-list button').length;
    for (let at = 0; at < count; at += 1) {
      const button = document.querySelectorAll('.dws-review-card .dws-review-list button')[at];
      if (button?.textContent !== '보기') continue;
      press(button);
      await settle();
      looks.push([look(hands), document.getElementById('dws-calc')?.hidden, (document.activeElement as HTMLElement).dataset.dwsFormKey]);
    }
    for (let turn = 0; turn < 40; turn += 1) {
      const button = [...document.querySelectorAll('.dws-review-card .dws-review-list button')].find((one) => one.textContent === '끄기');
      if (!button) break;
      press(button);
      looks.push([look(hands), hands.state.sheets.map((sheet) => sheet.review)]);
    }
    looks.push(JSON.stringify(hands.call('reviewSheets', hands.state.sheets)), hands.state.sheets.map((sheet) => sheet.review));
    hands.call('showReview', []);
    return [...looks, look(hands)];
  });
  expect(shown.size).toBeGreaterThan(1);
  expect(seen.filter((one) => String(one).includes('계산 칸을 연다')).length).toBe(1);
  expect(seen.length).toBeGreaterThan(15);
});

test('검수하다 넘어지거나 권한이 없으면 메모를 내지 않는다', async () => {
  for (const canSave of [true, false]) {
    await sameSaving({ loaded: { ...sheets({ objects: CROWDED }).loaded, can_save: canSave } }, (hands) => {
      const broken = { id: 'x', name: '깨짐', get review(): never { throw new Error('깨짐'); }, form: {}, objects: [] };
      const calm = { id: 'y', name: '메모 없음', review: { seen: [] }, form: { customer_name: '홍길동', phone: '000', address: '주소', sales_manager: '김철수' }, objects: [] };
      return Promise.resolve([JSON.stringify(hands.call('reviewSheets', [broken, calm, ...hands.state.sheets])), calm, look(hands)]);
    });
  }
});

test('한 조각이 넘어져도 나머지 조각은 알림을 듣는다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    const heard: unknown[] = [], handlers = hands.get<Record<string, ((data: unknown) => void)[]>>('coreHandlers');
    handlers.change = [(data) => { heard.push(['첫째', data]); handlers.change!.push(() => { heard.push('늦게 온 것'); }); }, () => { throw new Error('넘어짐'); }, (data) => { heard.push(['셋째', data]); }];
    hands.call('emitCore', '없는 일', {});
    hands.call('emitCore', 'change', { ids: ['a'] });
    hands.call('markDirty');
    return [heard, look(hands)];
  });
});
