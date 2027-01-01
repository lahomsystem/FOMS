import { expect, it } from 'vitest';
import { doneOrder, materials } from './sheet-data';
import { ADD, LIST, type Screen, later, notJson, ok, refuse, sameInBoth } from './sheet-screen';

const picker = (screen: Screen): boolean => screen.need('[data-mat-picker]').classList.contains('on');
const listed = (screen: Screen): string[] => screen.texts('[data-pk-names] .chip');
const last = (texts: string[]): string | undefined => texts.slice(-1)[0];
const names = (screen: Screen): string[] => screen.texts('.mrow .nm');

type Listener = (err: unknown) => void;
type Node = { listeners(name: string): Listener[]; removeAllListeners(name: string): void; on(name: string, run: Listener): void };
const node = (globalThis as unknown as { process: Node }).process;

async function open(screen: Screen, sheet = 1): Promise<void> {
  await screen.click('#card');
  if (sheet) await screen.click('.dwg', sheet);
  await screen.click('[data-mat-add]');
}

/** 이름을 적고 "자재 목록에도 넣기" 를 고른다. */
async function writeForList(screen: Screen, name: string): Promise<void> {
  await screen.type('[data-pk-free]', name);
  screen.need<HTMLInputElement>('[data-pk-tolist]').checked = true;
}

it('아직 안 넣은 본사 자재를 종류별로 보이고, 모르는 종류는 기타로 모은다', async () => {
  await sameInBoth({}, async (screen) => {
    await open(screen);
    expect(picker(screen)).toBe(true);
    expect(screen.texts('.pkcat')).toEqual(['엣지', '유리·거울', '기타']);
    expect(screen.need('.pkcat .pill', 1).className).toBe('pill k-pb15');
    expect(listed(screen)).toEqual(['흰 엣지 m', '<거울> & "유리" 장', '종류 모르는 풀 통']);
    expect(screen.texts('[data-pk-units] .chip')).toEqual(['장', 'm', '개', '롤', '통']);
    expect(screen.need('[data-pk-unitrow]').hidden).toBe(true);
  });
});

it('목록의 자재를 고르면 수량 1 인 줄이 생기고 고르기 칸이 닫힌다', async () => {
  await sameInBoth({}, async (screen) => {
    await open(screen);
    await screen.click('[data-pk-names] .chip');
    expect(screen.text('[data-pk-names] .chip.on')).toBe('흰 엣지 m');
    await screen.click('[data-pk-ok]');
    expect([last(names(screen)), last(screen.texts('.mrow .n')), picker(screen)]).toEqual(['흰 엣지', '1', false]);
    expect(screen.text('[data-mat-toast]')).toBe('흰 엣지 줄을 넣었어요');
    await screen.click('[data-mat-add]');
    expect(listed(screen)).toEqual(['<거울> & "유리" 장', '종류 모르는 풀 통']);
  });
});

it('더 고를 자재가 없으면 다 넣었다고 알린다', async () => {
  await sameInBoth({ replies: { [LIST]: [ok({ materials: materials().slice(0, 3) })] } }, async (screen) => {
    await open(screen);
    expect(screen.text('[data-pk-names]')).toBe('본사 목록의 자재를 이미 다 넣었어요');
  });
});

it('직접 적기 시작하면 고른 자재를 풀고, 고른 단위로 줄을 넣는다', async () => {
  await sameInBoth({}, async (screen) => {
    await open(screen);
    await screen.click('[data-pk-names] .chip');
    await screen.type('[data-pk-free]', `  ${'나'.repeat(45)}  `);
    expect(document.querySelector('[data-pk-names] .chip.on')).toBeNull();
    expect(screen.need('[data-pk-unitrow]').hidden).toBe(false);
    await screen.press('[data-pk-units]', '롤');
    expect(screen.text('[data-pk-units] .chip.on')).toBe('롤');
    await screen.click('[data-pk-ok]');
    expect([last(names(screen)), last(screen.texts('.mrow .u'))]).toEqual(['나'.repeat(40), '롤']);
  });
});

it('적다가 목록의 자재를 누르면 적은 글을 지운다', async () => {
  await sameInBoth({}, async (screen) => {
    await open(screen);
    await screen.type('[data-pk-free]', '적던 글');
    await screen.click('[data-pk-names] .chip', 1);
    expect([screen.need<HTMLInputElement>('[data-pk-free]').value, screen.need('[data-pk-unitrow]').hidden]).toEqual(['', true]);
  });
});

it('아무것도 고르지 않으면 알려 주고, 그만두면 닫히고, 다시 열면 처음부터 고른다', async () => {
  await sameInBoth({}, async (screen) => {
    await open(screen);
    await screen.click('[data-pk-ok]');
    expect([screen.text('[data-mat-toast]'), picker(screen)]).toEqual(['자재를 고르거나 이름을 적어 주세요', true]);
    await writeForList(screen, '적던 글');
    await screen.press('[data-pk-units]', '통');
    await screen.click('[data-pk-cancel]');
    expect(picker(screen)).toBe(false);
    await screen.click('[data-mat-add]');
    expect(screen.need<HTMLInputElement>('[data-pk-tolist]').checked).toBe(false);
    expect([screen.text('[data-pk-units] .chip.on'), screen.need<HTMLInputElement>('[data-pk-free]').value]).toEqual(['장', '']);
  });
});

it('자재 목록에도 넣기를 고르면 서버에 넣고 받은 자재로 줄을 만든다', async () => {
  const added = { id: 50, name: '새 시트', category: 'ETC', unit: '롤', models: [], pinned: false, active: true };
  const seen = await sameInBoth({ replies: { [ADD]: [ok({ material: added })] } }, async (screen) => {
    await open(screen);
    await writeForList(screen, ' 새 시트 ');
    await screen.press('[data-pk-units]', '롤');
    await screen.click('[data-pk-ok]');
    expect([last(names(screen)), screen.text('[data-mat-toast]')]).toEqual(['새 시트', '새 시트 를 자재 목록에도 넣었어요']);
    expect(screen.body()).toEqual({ name: '새 시트', category: 'ETC', unit: '롤' });
    await screen.click('[data-mat-add]');
    await writeForList(screen, '새 시트');
    await screen.click('[data-pk-ok]');
    expect(names(screen).filter((name) => name === '새 시트')).toHaveLength(1);
  });
  expect(seen.sent.filter((one) => one.init.method === 'POST')).toHaveLength(2);
});

it('목록에 넣지 못하면 까닭을 알리고 줄도 넣지 않는다', async () => {
  const replies = { [ADD]: [refuse(409, '이미 있는 이름이에요'), notJson(500), ok({}), 'cut' as const] };
  await sameInBoth({ replies }, async (screen) => {
    await open(screen);
    await writeForList(screen, '새 시트');
    const said: string[] = [];
    for (let turn = 0; turn < 4; turn += 1) {
      await screen.click('[data-pk-ok]');
      said.push(screen.text('[data-mat-toast]'));
    }
    const failed = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
    expect(said).toEqual(['이미 있는 이름이에요', failed, failed, '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.']);
    expect([names(screen), picker(screen)]).toEqual([['MDF 18T', 'PB 15T', '기타'], true]);
  });
});

it('목록에 넣는 동안 또 눌러도 한 번만 보낸다', async () => {
  const seen = await sameInBoth({ get replies() { return { [ADD]: [new Promise<never>(() => undefined)] }; } }, async (screen) => {
    await open(screen);
    await writeForList(screen, '새 시트');
    await screen.click('[data-pk-ok]');
    await screen.click('[data-pk-ok]');
  });
  expect(seen.sent.filter((one) => one.init.method === 'POST')).toHaveLength(1);
});

it('고른 뒤에 목록에서 없어진 자재는 줄도 알림도 만들지 않는다', async () => {
  const gone = materials().filter((one) => one.name !== '<거울> & "유리"');
  const replies = {
    [LIST]: [ok({ materials: materials() }), ok({ materials: gone })],
    'PUT /api/orders/7/production/materials/b2': [refuse(409, '도면이 바뀌었어요')],
    'GET /api/orders/7/production/materials': [ok(doneOrder())],
  };
  const lost: unknown[] = [];
  const kept = node.listeners('unhandledRejection');
  node.removeAllListeners('unhandledRejection');
  node.on('unhandledRejection', (err) => { lost.push(err); });
  try {
    await sameInBoth({ replies }, async (screen) => {
      await open(screen);
      await screen.click('[data-pk-names] .chip', 1);
      await screen.click('[data-mat-save]');
      await screen.click('[data-pk-ok]');
      expect([names(screen), picker(screen)]).toEqual([['MDF 18T', 'PB 15T', '기타'], true]);
      expect(screen.text('[data-mat-toast]')).toBe('도면이 바뀌었어요');
    });
    await new Promise((resolve) => { setTimeout(resolve, 0); });
  } finally {
    node.removeAllListeners('unhandledRejection');
    kept.forEach((run) => { node.on('unhandledRejection', run); });
  }
  // 옛 창은 여기서 오류를 냈고 화면에는 아무 일도 없었다.
  expect(lost).toHaveLength(1);
});

const sheetRow = { id: 50, name: '새 시트', category: 'ETC', unit: '장', models: [], pinned: false, active: true };

it('목록에 넣는 답이 20초 동안 없으면 알리고, 다시 눌러 이미 들어가 있으면 그 자재로 줄을 넣는다', async () => {
  const stage = { get replies() {
    return { [ADD]: [later(null).reply, refuse(409, '이미 있는 이름이에요')], [LIST]: [ok({ materials: materials() }), ok({ materials: [...materials(), sheetRow] })] };
  } };
  await sameInBoth(stage, async (screen) => {
    await open(screen);
    await writeForList(screen, '새 시트');
    await screen.click('[data-pk-ok]');
    await screen.wait(20_000);
    expect([screen.text('[data-mat-toast]'), picker(screen)]).toEqual(['응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.', true]);
    await screen.click('[data-pk-ok]');
    expect([names(screen).filter((name) => name === '새 시트').length, last(screen.texts('.mrow .n')), picker(screen)]).toEqual([1, '1', false]);
  });
});

it('목록에 넣는 사이에 저장이 끝나도 줄은 보이는 도면에 들어간다', async () => {
  let slow = later({ material: sheetRow });
  const stage = { get replies() {
    slow = later({ material: sheetRow });
    return { [ADD]: [slow.reply], 'PUT /api/orders/7/production/materials/b2': [ok(doneOrder())] };
  } };
  await sameInBoth(stage, async (screen) => {
    await open(screen);
    await writeForList(screen, '새 시트');
    await screen.click('[data-pk-ok]');
    await screen.click('[data-mat-save]');
    await slow.send();
    expect([last(names(screen)), last(screen.texts('.mrow .n'))]).toEqual(['새 시트', '1']);
  });
});
