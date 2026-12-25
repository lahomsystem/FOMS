/** 마감 띠와 엑셀 받기가 옛것과 같은 글 · 단추 · 파일을 만드는지 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { need, press, settled } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { bad, fixToday, openNew } from './support';
import type { Opened, Setup } from './support';
import { watchDownloads } from './download-support';
import { PEOPLE, SUMMARY, expectSame, monthReply, person } from './table-support';

fixToday();

const EXPORT = '/api/installer-pay/export';
const EXCEL = '[data-settlement-ip-act="excel"]';
const at = (name: string): string => `[data-settlement-ip-${name}]`;

/** 마감 띠에서 보이는 글과 단추. */
async function band({ root }: Opened): Promise<unknown> {
  const text = (name: string): unknown => [need(root, at(name)).textContent, need(root, at(name)).hidden];
  const buttons = Array.from(root.querySelectorAll<HTMLButtonElement>(`${at('closebadge')} button`), (node) => [node.textContent, node.disabled, node.title]);
  const close = need<HTMLButtonElement>(root, at('closebtn'));
  return {
    texts: ['progtxt', 'closebadge', 'footmsg', 'notices', 'ckhead', 'closemsg', 'footbar', 'hint-open', 'hint-closed'].map(text),
    done: need(root, at('progbar')).outerHTML, buttons, close: [close.hidden, close.disabled],
  };
}

const month = (closing: unknown, extra: object = {}) => (): Setup => ({ replies: monthReply({ people: PEOPLE, summary: SUMMARY, closing, ...extra }) });
const paid = (name: string, day: string | null): object => person(name, { paid: true, paid_at: day, statement_id: 7 });

describe('마감하기 전', () => {
  it.each([
    ['받은 것이 없다', undefined],
    ['비었다', null],
    ['0명', { people: 0, checked: 0, can_close: false, blocked: [{ code: 'NO_PEOPLE' }] }],
    ['남은 사람이 있다', { people: 3, checked: 1, can_close: false, blocked: [{ code: 'NOT_CHECKED' }, { code: 'NOT_OVER' }] }],
    ['남은 사람만 막는다', { people: 1200, checked: 1, blocked: [{ code: 'NOT_CHECKED' }] }],
    ['모두 확인했다', { people: 3, checked: 3, can_close: true, blocked: [] }],
    ['모두 확인했는데 막혔다', { people: 3, checked: 3, can_close: false, blocked: [{ code: 'NOT_CHECKED' }, { code: 'CHECKS_LEFT' }, { code: 'NO_SETTINGS' }] }],
    ['모르는 까닭', { people: 2, checked: 2, blocked: [{ code: 'ODD', message: '서버가 쓴 글' }, { code: 'ODD' }] }],
    ['확인한 수가 더 많다', { people: 2, checked: 5, can_close: true }],
    ['음수와 글자', { people: '3', checked: '-1', paid: 'x' }],
    ['반올림', { people: 7, checked: 2 }],
  ])('%s', async (_name, closing) => {
    await expectSame(month(closing), band);
  });

  it('마감할 수 없으면 단추를 막고, 남은 사람을 두 번 말하지 않는다', async () => {
    const { seen } = await expectSame(month({ people: 3, checked: 1, can_close: false, blocked: [{ code: 'NOT_CHECKED' }] }), band);
    const { close, texts } = seen as { close: boolean[]; texts: string[][] };
    expect(close).toEqual([false, true]);
    expect(texts[2]?.[0]).toBe('아직 2명 남았습니다 모두 확인해야 마감할 수 있습니다.');
  });
});

describe('마감한 뒤', () => {
  const PARTLY: [object, object[]] = [{ people: 2, checked: 2, paid: 1, can_reopen: false }, [paid('하늘', '2026-12-04T16:30:00'), person('나루', { statement_id: 2 })]];
  const cases: [string, object, object[]][] = [
    ['아무에게도 안 드렸다', { people: 2, checked: 2, paid: 0, can_reopen: true }, [person('하늘', { statement_id: 1 }), person('나루', { statement_id: 2 })]],
    ['드릴 명세서가 없다', { people: 1, checked: 1, paid: 0, can_reopen: true }, [person('하늘')]],
    ['몇 사람에게 드렸다', ...PARTLY],
    ['모두에게 드렸다', { people: 2, checked: 2, paid: 2, can_reopen: false }, [paid('하늘', '2026-12-05T01:00:00Z'), paid('나루', '2026-12-04T16:30:00Z')]],
    ['드린 날을 모른다', { people: 2, checked: 2, paid: 2 }, [paid('하늘', null), paid('나루', '')]],
    ['사람 수가 0', { people: 0, paid: 0 }, []],
    ['사람은 없는데 드린 수가 있다', { people: 0, paid: 2 }, []],
  ];
  it.each(cases)('%s', async (_name, closing, people) => {
    for (const isAdmin of [true, false]) {
      await expectSame(() => ({ ...month(closing, { people, closed: true })(), isAdmin }), band);
    }
  });

  it('마감 풀기는 관리자에게만 있고, 돈을 드렸으면 막힌다', async () => {
    const buttons = async (isAdmin: boolean): Promise<unknown> => {
      const { seen } = await expectSame(() => ({ ...month(PARTLY[0], { people: PARTLY[1], closed: true })(), isAdmin }), band);
      return (seen as { buttons: unknown }).buttons;
    };
    expect(await buttons(true)).toEqual([['마감 풀기', true, '돈을 드린 기사님이 있어 마감을 풀 수 없습니다.'], ['돈 드림 표시', false, '']]);
    expect(await buttons(false)).toEqual([['돈 드림 표시', false, '']]);
  });
});

it('알림은 달과 하루에서만 보이고, 한 해에서는 띠를 숨긴다', async () => {
  const notices = [{ code: 'UNSURE_DIFF', worker: '하늘', month: '2026-09' }, { code: 'NEGATIVE_TOTAL', worker: '나루', amount: -45000 }];
  for (const closed of [true, false]) {
    await expectSame(month({ people: 2, checked: 1, notices }, { closed }), async (opened) => {
      const seen = [band(opened)];
      for (const mode of ['day', 'year', 'month']) {
        await press(opened.root, `[data-settlement-ip-mode="${mode}"]`);
        if (mode !== 'year') seen.push(band(opened));
      }
      return seen;
    });
  }
});

/** 엑셀 파일 답. `disposition` 은 서버가 붙인 파일 이름 머리글. */
const file = (disposition?: string): Reply => () => () => new Response('엑셀', {
  headers: { 'Content-Type': 'application/vnd.ms-excel', ...(disposition === undefined ? {} : { 'Content-Disposition': disposition }) },
});
const excel = (reply: Reply) => (): Setup => ({ replies: { ...monthReply({ people: PEOPLE }), [`GET ${EXPORT}`]: reply } });
const message = ({ root }: Opened): unknown => {
  const say = need(root, at('closemsg'));
  const toast = need(root, at('toast'));
  return [say.textContent, say.className, toast.textContent, toast.hidden, need<HTMLButtonElement>(root, EXCEL).disabled];
};

/** 엑셀 단추를 누르고 파일과 안내를 적는다. */
async function take(opened: Opened): Promise<unknown> {
  const log = watchDownloads();
  await press(opened.root, EXCEL);
  await settled();
  return [log, message(opened)];
}

describe('엑셀', () => {
  it.each([
    ['한글 이름', `attachment; filename="pay.xlsx"; filename*=UTF-8''${encodeURIComponent('시공비 11월.xlsx')}`],
    ['영문 이름', 'attachment; filename="pay-2026-11.xlsx"'],
    ['풀 수 없는 이름', "attachment; filename=\"pay.xlsx\"; filename*=UTF-8''%E0%A4%A"],
    ['이름 없는 머리글', 'attachment'],
    ['머리글이 없다', undefined],
  ])('%s', async (_name, disposition) => {
    const { requests } = await expectSame(excel(file(disposition)), take);
    expect(requests.slice(-1)[0]).toMatchObject({ method: 'GET', path: EXPORT, query: { month: '2026-11' } });
  });

  it.each([
    ['400', () => bad(400, '마감한 달이 아닙니다.')],
    ['403', () => bad(403, null)],
    ['성공이라고 적힌 실패', () => json({ success: true, error: '무시할 글' }, 500)],
    ['빈 답', () => json(null, 500)],
    ['오류 화면', () => page(502)],
    ['끊김', () => cut],
  ] as [string, Reply][])('못 받으면 까닭을 보인다: %s', async (_name, reply) => {
    const { seen } = await expectSame(excel(reply), take);
    const [log, [say, , , , disabled]] = seen as [unknown[], unknown[]];
    expect(log).toEqual([]);
    expect(say).not.toBe('');
    expect(disabled).toBe(false);
  });

  it('한 사람 것만 받는다', async () => {
    const { requests, seen } = await expectSame(excel(file()), async (opened) => {
      need(opened.root, EXCEL).setAttribute('data-settlement-ip-for', '하늘 & 땅');
      return take(opened);
    });
    expect(requests.slice(-1)[0]).toMatchObject({ query: { month: '2026-11', worker: '하늘 & 땅' } });
    expect(JSON.stringify(seen)).toContain('설치시공비_2026-11_하늘 & 땅.xlsx');
  });

  it('받는 동안 겹쳐 눌러도 한 번만 묻고, 달을 바꿔도 물은 달의 이름을 쓴다', async () => {
    const waiting: ReturnType<typeof delayed>[] = [];
    const { requests, seen } = await expectSame(excel(() => {
      const next = delayed();
      waiting.push(next);
      return next.reply;
    }), async (opened) => {
      const log = watchDownloads();
      for (let time = 0; time < 3; time += 1) need(opened.root, EXCEL).click();
      await settled();
      const during = message(opened);
      await press(opened.root, '[data-settlement-ip-quick="this"]');
      waiting.slice(-1)[0]?.send(() => new Response('엑셀'));
      await settled();
      return [during, log, message(opened)];
    });
    expect(requests.filter((sent) => (sent as { path: string }).path === EXPORT)).toHaveLength(1);
    expect(JSON.stringify(seen)).toContain('설치시공비_2026-11.xlsx');
  });

  it('내려받은 뒤 4초가 지나면 주소를 거둔다', async () => {
    const opened = await openNew(excel(file())());
    const log = watchDownloads();
    await press(opened.root, EXCEL);
    await settled();
    await vi.waitFor(() => { expect(log).toHaveLength(4); });
    expect(log.slice(1)).toEqual([['내려받음', '설치시공비_2026-11.xlsx', 'blob:1', true], ['기다림', 4000], ['주소를 거둠', 'blob:1']]);
  });
});
