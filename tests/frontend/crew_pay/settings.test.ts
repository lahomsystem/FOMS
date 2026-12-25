/** 설정 화면을 열고 닫고 저장하는 일이 옛것과 같은지 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { settingsPart } from '../../../frontend/crew_pay/tab/settings/part';
import { need, press, settled } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { BACK, BODY, OPEN, SAVE, SETTINGS_API, answer, expectSame, look, opened, savedBy, settingsData, tick, write } from './settings-support';
import { bad, fixToday, good, openBoth, openNew } from './support';
import type { Opened } from './support';

const GET = `GET ${SETTINGS_API}`;
const PUT = `PUT ${SETTINGS_API}`;
const DIRTY = '[data-settlement-ip-settings-dirty]';
const MESSAGE = '[data-settlement-ip-settings-msg]';
const saved = (settings: unknown = settingsData(), version = 8): Reply => () => good({ version, settings });
const isDirty = ({ root }: Opened): boolean => !need(root, DIRTY).hidden;
const messageOf = ({ root }: Opened): string => need(root, MESSAGE).textContent ?? '';

/** 창을 닫으려 할 때 브라우저가 묻는가. */
function asksBeforeLeaving(): boolean {
  const event = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(event);
  return event.defaultPrevented;
}

fixToday();

describe('열기', () => {
  it('칸을 모두 채워 보인다', () => expectSame({}, opened((screen) => {
    expect(messageOf(screen)).toBe('');
    expect(need(screen.root, BODY).children.length).toBeGreaterThan(3);
  })));
  it('다시 눌러도 새로 받지 않고 제목으로만 간다', async () => {
    const { requests } = await expectSame({}, opened(async (screen) => {
      write(screen, '[data-ip-rate]', '1');
      await press(screen.root, OPEN);
      expect(document.activeElement?.id).toBe('foms-settle-ip-settings-title');
    }));
    expect(requests.filter((sent) => sent.path === SETTINGS_API)).toHaveLength(1);
  });
  it('볼 수 없는 사람에게는 서버가 준 까닭을 보인다', async () => {
    const replies: Reply[] = [() => bad(403, '회계팀과 관리자만 볼 수 있습니다.'), () => bad(403, null), () => bad(500, null), () => page(502), () => cut, () => good(null)];
    for (const reply of replies) {
      await expectSame({ replies: { [GET]: reply } }, opened(async (screen) => {
        expect(need(screen.root, MESSAGE).classList.contains('is-bad')).toBe(true);
        expect(need(screen.root, BODY).textContent).toBe('');
        await press(screen.root, BACK);
        screen.server.on(GET, answer());
        await press(screen.root, OPEN);
      }));
    }
  });
  it('불러오는 동안 안내를 보이고, 그사이 닫으면 늦게 온 답을 버린다', () => {
    const late = [delayed(), delayed()];
    let turn = 0;
    return expectSame(() => ({ replies: { [GET]: () => (late[turn] as ReturnType<typeof delayed>).reply } }), opened(async (screen) => {
      const before = look(screen);
      expect(messageOf(screen)).toBe('불러오는 중입니다…');
      await press(screen.root, BACK);
      late[turn]?.send(good({ version: 7, settings: settingsData() }));
      turn += 1;
      await settled();
      expect(need(screen.root, BODY).textContent).toBe('');
      return before;
    }));
  });
  it('열려 있던 확인 필요 화면과 기사님 창만 닫는다', async () => {
    const { tab: whole, opened: screen } = (await openBoth()).now;
    const hide = vi.fn();
    const close = vi.fn();
    const parts = { ...whole.parts, issues: { ...whole.parts.issues, hide }, detail: { ...whole.parts.detail, close } };
    const tab = { ...whole, parts };
    screen.server.on(GET, answer());
    const part = settingsPart(tab);
    part.open();
    expect([hide, close].map((called) => called.mock.calls.length)).toEqual([0, 0]);
    need(tab.root, BACK).click();
    tab.boxes.issues.hidden = false;
    tab.state.panelKey = 'key-가나다';
    part.open();
    expect([hide, close].map((called) => called.mock.calls.length)).toEqual([1, 1]);
    await settled();
  });
});

describe('저장하지 않은 내용', () => {
  it('고치면 표시하고, 계산해 보는 칸은 세지 않는다', () => expectSame({}, opened(async (screen) => {
    expect(isDirty(screen)).toBe(false);
    expect(asksBeforeLeaving()).toBe(false);
    const calc = document.createElement('input');
    const box = document.createElement('div');
    box.setAttribute('data-ip-calc', '1');
    box.append(calc);
    need(screen.root, BODY).append(box);
    calc.dispatchEvent(new Event('input', { bubbles: true }));
    box.remove();
    expect(isDirty(screen)).toBe(false);
    write(screen, '[data-ip-rate]', '46000');
    expect(isDirty(screen)).toBe(true);
    expect(asksBeforeLeaving()).toBe(true);
  })));
  it('줄을 더하거나 지우거나 옮겨도 표시한다', async () => {
    for (const button of ['[data-ip-add-rate]', '[data-ip-add-extra]', '[data-ip-add-rule]', '[data-ip-extras] [data-ip-del]', '[data-ip-down]']) {
      await expectSame({}, opened(async (screen) => {
        await press(need(screen.root, BODY), button);
        expect(isDirty(screen)).toBe(true);
      }));
    }
  });
  it('나갈 때 묻고, 머물겠다고 하면 고친 것이 남는다', async () => {
    const { seen } = await expectSame({}, opened(async (screen) => {
      const confirm = vi.fn().mockReturnValueOnce(false).mockReturnValue(true);
      vi.stubGlobal('confirm', confirm);
      write(screen, '[data-ip-rate]', '46000');
      await press(screen.root, BACK);
      const stayed = look(screen);
      expect(need(screen.root, '[data-settlement-ip-settings-view]').hidden).toBe(false);
      await press(screen.root, BACK);
      expect(asksBeforeLeaving()).toBe(false);
      await press(screen.root, BACK);
      return [stayed, confirm.mock.calls];
    }));
    expect((seen as unknown[])[1]).toEqual([['저장하지 않은 내용이 있습니다. 저장하지 않고 돌아갈까요?'], ['저장하지 않은 내용이 있습니다. 저장하지 않고 돌아갈까요?']]);
  });
  it('다른 화면으로 갈아 끼운 뒤에는 묻지 않는다', async () => {
    const screen = await openNew({ replies: { [GET]: answer() } });
    await press(screen.root, OPEN);
    write(screen, '[data-ip-rate]', '46000');
    expect(asksBeforeLeaving()).toBe(true);
    screen.shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    expect(asksBeforeLeaving()).toBe(false);
  });
  it('고친 것이 없으면 묻지 않는다', () => expectSame({}, opened(async (screen) => {
    const confirm = vi.fn();
    vi.stubGlobal('confirm', confirm);
    await press(screen.root, BACK);
    expect(confirm).not.toHaveBeenCalled();
  })));
});

describe('저장', () => {
  it('고친 것이 없으면 받은 설정을 그대로 보낸다', async () => {
    const result = await expectSame({ replies: { [PUT]: saved() } }, opened((screen) => press(screen.root, SAVE)));
    const [before, last] = settingsData().price_versions as object[];
    // 비어 있던 단위는 화면이 '건' 으로 채운다.
    const extras = [{ key: 'k1', label: '사다리차', unit_price: 120000, unit: '회', free_amount: false }, { key: 'k2', label: '폐기물', unit_price: 0, unit: '건', free_amount: true }];
    expect(savedBy(result)).toEqual([{ base_version: 7, settings: settingsData({ price_versions: [before, { ...last, extras }] }) }]);
  });
  it('저장하면 새 버전으로 다시 그리고 금액을 새로 센다', async () => {
    const result = await expectSame({ replies: { [PUT]: saved(settingsData({ pay_day: null })) } }, opened(async (screen) => {
      const scroll = vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
      vi.stubGlobal('scrollY', 340);
      write(screen, '[data-ip-payday]', '');
      await press(screen.root, SAVE);
      expect(isDirty(screen)).toBe(false);
      expect(scroll.mock.calls[0]).toEqual([0, 340]);
      scroll.mockRestore();
      await press(screen.root, SAVE);
    }));
    expect(savedBy(result).map((body) => (body as { base_version: number }).base_version)).toEqual([7, 8]);
    expect(result.requests.filter((sent) => sent.path.endsWith('/month'))).toHaveLength(3);
  });
  it('저장하는 동안에는 단추를 잠가 겹쳐 눌러도 한 번만 보낸다', async () => {
    const late = [delayed(), delayed()];
    let turn = 0;
    const result = await expectSame(() => ({ replies: { [PUT]: () => (late[turn] as ReturnType<typeof delayed>).reply } }), opened(async (screen) => {
      const button = need<HTMLButtonElement>(screen.root, SAVE);
      button.click();
      button.disabled = false;
      button.click();
      button.disabled = true;
      const waiting = look(screen);
      late[turn]?.send(good({ version: 8, settings: settingsData() }));
      turn += 1;
      await settled();
      expect(need<HTMLButtonElement>(screen.root, SAVE).disabled).toBe(false);
      return waiting;
    }));
    expect(savedBy(result)).toHaveLength(1);
  });
  it('다른 사람이 먼저 저장했으면 최신 설정을 다시 보인다', async () => {
    const newest = settingsData({ office_phone: '02-1111-1111' });
    for (const next of [answer(newest, 9), () => bad(500, null)] as Reply[]) {
      await expectSame({ replies: { [PUT]: () => bad(409, '다른 사람이 먼저 저장했습니다.') } }, opened(async (screen) => {
        write(screen, '[data-ip-phone]', '02-2222-2222');
        screen.server.on(GET, next);
        await press(screen.root, SAVE);
        expect(messageOf(screen)).toBe('다른 사람이 먼저 저장했습니다. 최신 설정을 다시 불러왔으니, 고친 것을 다시 넣어 주세요.');
        screen.server.on(PUT, saved());
        const button = screen.root.querySelector<HTMLElement>(SAVE);
        button?.click();
      }));
    }
  });
  it('저장하지 못하면 고친 것을 남기고 까닭을 보인다', async () => {
    const replies: Reply[] = [() => bad(400, '전화번호가 틀렸습니다.'), () => bad(403, '권한이 없습니다.'), () => bad(500, null), () => page(502), () => cut,
      () => json({ success: false, message: '막혔습니다.' })];
    for (const reply of replies) {
      await expectSame({ replies: { [PUT]: reply } }, opened(async (screen) => {
        write(screen, '[data-ip-phone]', '02-2222-2222');
        await press(screen.root, SAVE);
        expect(isDirty(screen)).toBe(true);
        expect(need<HTMLButtonElement>(screen.root, SAVE).disabled).toBe(false);
        expect(need<HTMLInputElement>(screen.root, '[data-ip-phone]').value).toBe('02-2222-2222');
      }));
    }
  });
  it('저장한 뒤 달을 못 받아도 저장한 것은 남는다', () => expectSame({ replies: { [PUT]: saved() } }, opened(async (screen) => {
    screen.server.on('GET /api/installer-pay/month', () => bad(500, null));
    tick(screen, '[data-ip-phone-vis]', true, 2);
    await press(screen.root, SAVE);
    expect(isDirty(screen)).toBe(false);
  })));
});
