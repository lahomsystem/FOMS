/** 설정의 운임표와 '바로 계산해 보기'가 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { need, press, settled, textOf } from '../support/screen';
import { cut, delayed } from '../support/server';
import type { Reply } from '../support/server';
import { BODY, PREVIEW_API, SAVE, SETTINGS_API, answer, expectSame, look, opened, savedBy, settingsData, write } from './settings-support';
import { bad, fixToday, good } from './support';
import type { Opened, Setup } from './support';

type Fill = (screen: Opened) => Promise<unknown> | void;
interface Payload { freight?: object; origin: object; price_versions: { freight: object }[] }

const OUT = '[data-ip-calc-out]';
const FIELD = '[data-ip-frin]';
const setupOf = (settings: unknown = settingsData(), preview?: Reply): Setup => ({
  replies: {
    [`GET ${SETTINGS_API}`]: answer(settings), [`PUT ${SETTINGS_API}`]: () => good({ version: 8, settings }),
    ...(preview ? { [`POST ${PREVIEW_API}`]: preview } : {}),
  },
});
const waited = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 350); });
const pick = ({ root }: Opened, km: string): Promise<void> => press(need(root, BODY), `[data-ip-km-pick="${km}"]`);

async function saveWith(fill: Fill, settings: unknown = settingsData()): Promise<Payload | undefined> {
  const result = await expectSame(setupOf(settings), opened(async (screen) => {
    await fill(screen);
    const before = look(screen);
    if (screen.root.querySelector(SAVE)) await press(screen.root, SAVE);
    return before;
  }));
  return (savedBy(result) as { settings: Payload }[])[0]?.settings;
}

fixToday();

describe('저장할 운임', () => {
  it.each(['', '0', '-3', '12,000', '많이', '1.5'])('칸에 "%s" 을 적었을 때', async (text) => {
    for (const at of [0, 2, 4]) await saveWith((screen) => write(screen, FIELD, text, at));
  });
  it('빈 칸은 빼고, 0 은 보낸다', async () => {
    const sent = await saveWith((screen) => { write(screen, FIELD, ''); write(screen, FIELD, '0', 1); });
    expect(sent?.price_versions[sent.price_versions.length - 1]?.freight).toEqual({ base: 0, step_km: 10, step_pay: 0, round_up_km: 5 });
  });
  it('주소를 바꾸면 좌표를 비우고, 그대로면 둔다', async () => {
    expect((await saveWith(() => undefined))?.origin).toEqual({ address: '가상시 시험로 1', lat: 37.5, lng: 127.1 });
    expect((await saveWith((screen) => write(screen, '[data-ip-origin]', ' 가상시 시험로 2 ')))?.origin)
      .toEqual({ address: '가상시 시험로 2', lat: null, lng: null });
    await saveWith((screen) => write(screen, '[data-ip-origin]', ''));
    for (const origin of [undefined, {}, { address: '가상시 시험로 3' }, { address: '', lat: 1, lng: 2 }]) {
      await saveWith(() => undefined, settingsData({ origin }));
    }
  });
});

describe('바로 계산해 보기', () => {
  const byKm: Reply = ({ body }) => {
    const { km } = body as { km: number };
    return good({ km: Math.round(km), freight: km < 80 ? 0 : 20000 });
  };
  it('거리를 고르면 곧바로 계산한다', async () => {
    for (const km of ['79.4', '85.6', '95', '96', '200']) await expectSame(setupOf(settingsData(), byKm), opened((screen) => pick(screen, km)));
  });
  it('다섯 칸을 다 채우지 않으면 과정을 풀지 않는다', async () => {
    const freights = [{}, { free_km: 80, base: 1, step_km: 0, step_pay: 1, round_up_km: 5 }, { free_km: 0, base: 0, step_km: 1, step_pay: 0, round_up_km: 0 }];
    for (const freight of freights) {
      await expectSame(setupOf(settingsData({ price_versions: [{ effective_date: '2026-10-01', freight }] }), byKm), opened((screen) => pick(screen, '96')));
    }
  });
  it('잇달아 고치면 잠시 뒤 한 번만 묻는다', async () => {
    const { requests } = await expectSame(setupOf(settingsData(), byKm), opened(async (screen) => {
      write(screen, '[data-ip-km]', '90');
      write(screen, FIELD, '70');
      write(screen, '[data-ip-km]', '91.5');
      await waited();
    }));
    expect(requests.filter((sent) => sent.path === PREVIEW_API).map((sent) => (sent.body as { km: number }).km)).toEqual([85.6, 91.5]);
  });
  it('거리가 비었거나 음수면 묻지 않는다', async () => {
    for (const km of ['', '-1', '0']) {
      await expectSame(setupOf(settingsData(), byKm), opened(async (screen) => { write(screen, '[data-ip-km]', km); await waited(); }));
    }
  });
  it('거절, 끊김, 빈 답', async () => {
    const replies: Reply[] = [() => bad(400, '거리가 너무 멉니다.'), () => bad(403, null), () => cut, () => good(null)];
    for (const reply of replies) await expectSame(setupOf(settingsData(), reply), opened(() => undefined));
  });
  it('늦게 온 앞 답은 버린다', async () => {
    const { seen } = await expectSame(() => {
      const late = delayed();
      let count = 0;
      return { ...setupOf(settingsData(), (sent) => {
        count += 1;
        if (count === 1) return late.reply;
        late.send(good({ km: 1, freight: 1 }));
        return byKm(sent);
      }) };
    }, opened(async (screen) => {
      await pick(screen, '200');
      await settled();
      return textOf(screen.root, OUT);
    }));
    expect(seen).toContain('200km');
  });
  it('화면을 떠나면 기다리던 계산을 그만둔다', async () => {
    const { requests } = await expectSame(setupOf(settingsData(), byKm), opened((screen) => {
      write(screen, '[data-ip-km]', '90');
    }));
    await waited();
    expect(requests.filter((sent) => sent.path === PREVIEW_API)).toHaveLength(1);
  });
});
