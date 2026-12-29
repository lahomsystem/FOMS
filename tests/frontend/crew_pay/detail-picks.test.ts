/** 품목의 시공자를 바꾸고 빼고 되돌리는 창이 옛것과 같은 글을 보이고 같은 요청을 보내는지 견준다. */

import { describe, expect, it } from 'vitest';
import { need, press, settled } from '../support/screen';
import { cut, delayed } from '../support/server';
import type { Reply } from '../support/server';
import { DIALOG, ENTRIES_API, PANEL, PEOPLE, SETTINGS_API, busy, expectSame, line, openPerson, plain, pressText, replies } from './detail-support';
import type { Same } from './detail-support';
import { bad, fixToday, good } from './support';
import type { Opened } from './support';
import { day } from './table-support';

fixToday();

const OK = '[data-settlement-ip-dok]';
const NAME_BOX = '.s-ipi-who-box';

const dialogNow = ({ root }: Opened): string => {
  const box = need(root, DIALOG);
  const checked = Array.from(box.querySelectorAll<HTMLInputElement>(NAME_BOX), (name) => `${name.value}:${name.checked}`);
  return `${box.hidden} ${need<HTMLButtonElement>(root, OK).disabled} ${checked.join()} ${box.textContent.replace(/\s+/g, ' ')}`;
};
async function tick({ root }: Opened, name: string): Promise<void> {
  const box = Array.from(root.querySelectorAll<HTMLInputElement>(`${DIALOG} ${NAME_BOX}`)).find(({ value }) => value === name);
  if (!box) throw new Error(`이름 칸이 없습니다: ${name}`);
  box.checked = !box.checked;
  box.dispatchEvent(new Event('input', { bubbles: true }));
  await settled();
}
async function writeReason({ root }: Opened, text: string): Promise<void> {
  const box = need<HTMLTextAreaElement>(root, `${DIALOG} textarea`);
  box.value = text;
  box.dispatchEvent(new Event('input', { bubbles: true }));
  await settled();
}
const pressLabel = ({ root }: Opened, label: string): Promise<void> => press(need(root, PANEL), `button[aria-label="${label}"]`);
const posts = ({ requests }: Same): unknown[] => requests.filter(({ method }) => method === 'POST');
const run = (act: (opened: Opened) => Promise<unknown>, more: () => Record<string, Reply> = () => ({}), month: () => object = () => ({})): Promise<Same> => (
  expectSame(() => ({ isAdmin: true, replies: replies(month(), more()) }), async (opened) => {
    await openPerson(opened);
    return act(opened);
  }));

describe('시공자 바꾸기', () => {
  it('고른 수에 따라 나눔 글과 단추 잠금이 바뀌고, 바꾸면 요청을 보내고 새로 읽는다', async () => {
    const same = await run(async (opened) => {
      await pressText(need(opened.root, PANEL), '시공자 바꾸기');
      const looks = [dialogNow(opened)];
      for (const name of ['김철수', '홍길동', '김철수', '이영희', '홍길동']) {
        await tick(opened, name);
        looks.push(dialogNow(opened));
      }
      await press(opened.root, OK);
      return [...looks, dialogNow(opened)];
    });
    expect(posts(same)).toMatchObject([{ path: ENTRIES_API, body: { kind: 'WORKER', work_date: '2026-11-05', order_id: 31, item_ref: 'a', workers: ['홍길동', '이영희'] } }]);
    expect((same.seen as string[]).some((text) => text.includes('똑같이 나눕니다'))).toBe(true);
  });
  it('이미 바꾼 품목이면 바꾼 번호를 함께 보낸다', async () => {
    const same = await run(async (opened) => {
      await pressText(need(opened.root, PANEL), '시공자 바꾸기', 2);
      await tick(opened, '이영희');
      await press(opened.root, OK);
    });
    expect(posts(same)).toMatchObject([{ body: { replaces: 73, item_ref: 'c' } }]);
  });
  it('일곱 명은 고를 수 없고, 설정에 없는 지금 시공자도 고를 이름에 든다', async () => {
    const names = ['가', '나', '다', '라', '마', '바', '사'].map((name) => ({ name: `${name}기사` }));
    const settings = { workers: [...names, { name: '' }, null, { name: '가기사' }] };
    const { seen } = await run(async (opened) => {
      await pressText(need(opened.root, PANEL), '시공자 바꾸기');
      const looks = [dialogNow(opened)];
      for (const { name } of names.slice(0, 6)) await tick(opened, name);
      looks.push(dialogNow(opened));
      await press(opened.root, OK);
      return [...looks, dialogNow(opened)];
    }, () => ({ [`GET ${SETTINGS_API}`]: () => good({ version: 1, settings }) }));
    expect((seen as string[])[1]).toMatch(/^false true/);
  });
  it.each<[string, () => Reply]>([
    ['기사님이 없는 설정', () => () => good({ version: 1, settings: { workers: [] } })],
    ['빈 설정', () => () => good({})],
    ['거절', () => () => bad(500, '설정을 못 읽었습니다.')],
    ['끊김', () => () => cut],
  ])('설정이 온전하지 않을 때: %s', async (_name, settings) => {
    await run(async (opened) => {
      await pressText(need(opened.root, PANEL), '시공자 바꾸기');
      return dialogNow(opened);
    }, () => ({ [`GET ${SETTINGS_API}`]: settings() }));
  });
  it('저장을 거절하거나 끊기면 까닭을 보이고 다시 누를 수 있다', async () => {
    for (const reply of [() => bad(409, '그새 바뀌었습니다.'), () => cut, () => bad(500, null)]) {
      const { seen } = await run(async (opened) => {
        await pressText(need(opened.root, PANEL), '시공자 바꾸기');
        await tick(opened, '이영희');
        await press(opened.root, OK);
        return dialogNow(opened);
      }, () => ({ [`POST ${ENTRIES_API}`]: reply }));
      expect(seen).toMatch(/^false false/);
    }
  });
  it('저장하는 동안 거듭 눌러도 한 번만 보낸다', async () => {
    let late = delayed();
    const same = await run(async (opened) => {
      await pressText(need(opened.root, PANEL), '시공자 바꾸기');
      await tick(opened, '이영희');
      need(opened.root, OK).click();
      need(opened.root, OK).click();
      await settled();
      const during = dialogNow(opened);
      late.send(good({}));
      await settled();
      return [during, dialogNow(opened)];
    }, () => {
      late = delayed();
      return { [`POST ${ENTRIES_API}`]: () => late.reply };
    });
    expect(posts(same)).toHaveLength(1);
  });
});

describe('품목 빼기', () => {
  it('까닭을 적어야 빼고, 함께 맡은 사람을 알린다', async () => {
    const same = await run(async (opened) => {
      await pressText(need(opened.root, PANEL), '이 품목 빼기');
      const looks = [dialogNow(opened)];
      await writeReason(opened, '   ');
      looks.push(dialogNow(opened));
      await writeReason(opened, ' 외주가 달았음 ');
      looks.push(dialogNow(opened));
      await press(opened.root, OK);
      return looks;
    });
    expect(posts(same)).toMatchObject([{ path: ENTRIES_API, body: { workers: [], cleared: true, reason: '외주가 달았음' } }]);
    expect((same.seen as string[])[1]).toMatch(/^false true/);
  });
  it('같은 품목을 함께 맡은 사람을 모두 센다', async () => {
    const shared = (): object => ({ people: ['홍길동', '김철수', '이영희'].map((worker, at) => plain(worker, {
      days: [day(at < 2 ? '2026-11-05' : '2026-11-06', { lines: [line({ workers_picked: true, worker_pick_entry_id: at < 1 ? 73 : 72 + at })] })],
    })) });
    const { seen } = await run(async (opened) => {
      await pressText(need(opened.root, PANEL), '이 품목 빼기');
      return dialogNow(opened);
    }, undefined, shared);
    expect(seen).toContain('홍길동 · 김철수');
    expect(seen).not.toContain('이영희');
  });
});

describe('되돌리기', () => {
  it.each([
    ['정한 시공자 되돌리기', 73], ['정한 분류 되돌리기', 74], ['뺀 품목 되돌리기', 93],
  ])('%s', async (label, entryId) => {
    const same = await run(async (opened) => {
      await pressLabel(opened, label);
      const looks = [dialogNow(opened)];
      await writeReason(opened, '잘못 눌렀음');
      await press(opened.root, OK);
      return [...looks, dialogNow(opened)];
    }, () => ({ [`POST ${ENTRIES_API}/${entryId}/void`]: () => good({}) }));
    expect(posts(same)).toMatchObject([{ path: `${ENTRIES_API}/${entryId}/void`, body: { reason: '잘못 눌렀음' } }]);
  });
  it('직접 고친 금액 셋을 차례로 자동으로 되돌리려다 거절당한다', async () => {
    for (const [what, entryId] of [['이 줄 시공비', 72], ['5자 채움', 78], ['하루 운임', 79]] as const) {
      const same = await run(async (opened) => {
        await pressText(need(opened.root, PANEL), `${what} 자동으로 되돌리기`);
        const looks = [dialogNow(opened)];
        await writeReason(opened, '다시 셈');
        await press(opened.root, OK);
        return [...looks, dialogNow(opened)];
      }, () => ({ [`POST ${ENTRIES_API}/${entryId}/void`]: () => bad(409, '마감한 달입니다.') }));
      expect(posts(same)).toMatchObject([{ path: `${ENTRIES_API}/${entryId}/void` }]);
      expect((same.seen as string[])[1]).toContain('마감한 달입니다.');
      expect((same.seen as string[])[0]?.includes('라마바 님 운임은 고친 그대로 남으니')).toBe(what === '하루 운임');
    }
  });
});

it('창의 단추를 하나씩 눌러 뜨는 창과 보내는 요청이 같다', async () => {
  const count = (await run(({ root }) => Promise.resolve(root.querySelectorAll(`${PANEL} .s-ipp-det button`).length))).seen as number;
  expect(count).toBeGreaterThan(30);
  await run(async (opened) => {
    const looks: string[] = [];
    for (let at = 0; at < count; at += 1) {
      const button = opened.root.querySelectorAll<HTMLButtonElement>(`${PANEL} .s-ipp-det button`)[at];
      if (!button || button.textContent === '자수 넣기') continue;
      button.click();
      await settled();
      looks.push(`${button.textContent} ${dialogNow(opened)}`);
      if (!need(opened.root, DIALOG).hidden) await press(opened.root, '[data-settlement-ip-dcancel]');
    }
    return looks;
  }, undefined, () => ({ people: [busy(), ...PEOPLE().slice(1)] }));
}, 30000);
