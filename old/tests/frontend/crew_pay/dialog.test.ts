/** 설치 시공비 탭의 작은 입력 창: 옛 틀과 새 틀로 같은 창을 열어 견준다. */

import { describe, expect, it } from 'vitest';
import { askReason, openDialog } from '../../../frontend/crew_pay/tab/dialog';
import type { DialogOptions } from '../../../frontend/crew_pay/tab/dialog';
import { need, press, settled } from '../support/screen';
import { startServer } from '../support/server';
import { MONTH_API, fixToday, good, monthData, openBoth } from './support';
import type { Opened } from './support';

fixToday();

describe('작은 입력 창', () => {
  const BOX = '[data-settlement-ip-dbackdrop]';
  const OK = '[data-settlement-ip-dok]';
  const ALT = '[data-settlement-ip-dalt]';
  const parts = (root: HTMLElement) => ({
    html: need(root, BOX).outerHTML.replace(/ class=""/g, '').replace(/foms-settle-ip-f\d+/g, 'field'),
    focused: document.activeElement?.className,
  });

  interface Fixture { save: () => Promise<unknown>; swap?: () => Promise<unknown>; check?: () => string }

  /** 같은 창을 옛 틀과 새 틀로 열고 `act` 를 한 뒤 견준다. */
  async function dialogSame(fixture: () => Fixture, act: (root: HTMLElement, server: Opened['server']) => Promise<unknown>): Promise<void> {
    const { old, now } = await openBoth();
    const build = (body: HTMLElement) => { body.innerHTML = '<input type="radio" name="r"><input class="first"><select class="s"></select>'; };
    const oldFixture = fixture();
    const nowFixture = fixture();
    const oldServer = startServer();
    oldServer.on(`GET ${MONTH_API}`, () => good(monthData()));
    oldServer.on('GET /api/installer-pay/issues', () => good({ items: [], counts: {} }));
    old.names.run('openDialog', old.tab, {
      title: '추가 금액', sub: ['한 줄', '', { b: '굵게', t: ' 뒤' }], altText: nowFixture.swap && '대신', build,
      onOk: oldFixture.save, onAlt: oldFixture.swap, check: oldFixture.check, onInput: () => { need(old.opened.root, '.first').title += 'i'; },
    });
    const oldSeen = [await act(old.opened.root, oldServer), parts(old.opened.root), oldServer.sentTo(`GET ${MONTH_API}`)];
    const nowServer = startServer();
    nowServer.on(`GET ${MONTH_API}`, () => good(monthData()));
    const options: DialogOptions = {
      title: '추가 금액', context: ['한 줄', '', { bold: '굵게', text: ' 뒤' }], altText: nowFixture.swap && '대신', build,
      onOk: nowFixture.save, onAlt: nowFixture.swap, check: nowFixture.check, onInput: () => { need(now.opened.root, '.first').title += 'i'; },
    };
    openDialog(now.tab, options);
    const nowSeen = [await act(now.opened.root, nowServer), parts(now.opened.root), nowServer.sentTo(`GET ${MONTH_API}`)];
    expect(nowSeen).toEqual(oldSeen);
  }
  const plain = (): Fixture => ({ save: async () => undefined });

  it('여는 모습', () => dialogSame(plain, async (root) => parts(root)));
  it('단추가 둘일 때', () => dialogSame(() => ({ ...plain(), swap: async () => { throw new Error('안 됩니다.'); } }), async (root) => {
    const before = parts(root);
    await press(root, ALT);
    return before;
  }));
  it('저장하면 닫고 다시 받는다. 겹쳐 눌러도 한 번이다', () => {
    const saves: number[] = [];
    let made = 0;
    return dialogSame(() => {
      const mine = made += 1;
      return { save: async () => { saves.push(mine); await settled(); } };
    }, async (root) => {
      need(root, OK).click();
      const during = parts(root);
      need(root, OK).click();
      need(root, ALT).click();
      await settled();
      await settled();
      await settled();
      return during;
    }).then(() => { expect(saves).toEqual([1, 2]); });
  });
  it('거절되면 창을 두고 까닭을 보인다', () => dialogSame(() => ({ save: async () => { throw new Error('이미 마감한 달입니다.'); } }), (root) => press(root, OK)));
  it('막힌 동안에는 저장하지 않고, 칸이 바뀌면 다시 본다', () => dialogSame(() => {
    let blocked = true;
    return { save: async () => undefined, swap: async () => { throw new Error('대신'); }, check: () => { const was = blocked; blocked = false; return was ? '막힘' : ''; } };
  }, async (root) => {
    const before = need<HTMLButtonElement>(root, OK).disabled;
    need(root, '.first').dispatchEvent(new Event('input', { bubbles: true }));
    need(root, '.first').dispatchEvent(new Event('change', { bubbles: true }));
    return before;
  }));
  it.each(['[data-settlement-ip-dcancel]', '[data-settlement-ip-dclose]'])('%s 로 닫는다', (selector) => dialogSame(plain, (root) => press(root, selector)));
  it('바깥을 눌러 닫는다. 창 안을 누르면 그대로다', () => dialogSame(plain, async (root) => {
    need(root, '.first').dispatchEvent(new Event('mousedown', { bubbles: true }));
    const before = need(root, BOX).hidden;
    need(root, BOX).dispatchEvent(new Event('mousedown', { bubbles: true }));
    return before;
  }));
  it('Esc 는 이 창만 닫고 다른 곳에 가지 않는다', () => dialogSame(plain, async (root) => {
    const heard: string[] = [];
    const hear = (event: Event): void => { heard.push((event as KeyboardEvent).key); };
    root.addEventListener('keydown', hear);
    for (const key of ['a', 'Escape', 'Escape']) need(root, '.first').dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
    root.removeEventListener('keydown', hear);
    return heard;
  }));
  it('까닭만 받는 창', async () => {
    const { old, now } = await openBoth();
    const act = async (root: HTMLElement) => {
      const seen = [parts(root), need<HTMLButtonElement>(root, OK).disabled];
      const box = need<HTMLTextAreaElement>(root, 'textarea');
      box.value = '  ';
      box.dispatchEvent(new Event('input', { bubbles: true }));
      seen.push(need<HTMLButtonElement>(root, OK).disabled);
      box.value = ' 금액이 틀림 ';
      box.dispatchEvent(new Event('input', { bubbles: true }));
      await press(root, OK);
      return [...seen, parts(root)];
    };
    const reasons: string[] = [];
    const run = async (reason: unknown) => { reasons.push(String(reason)); throw new Error('안 됩니다.'); };
    old.names.run('askReason', old.tab, { title: '마감 풀기', sub: '11월', okText: '풀기', line: '다시 확인합니다.', run });
    const oldSeen = await act(old.opened.root);
    askReason(now.tab, { title: '마감 풀기', context: ['11월'], okText: '풀기', hint: '다시 확인합니다.', run });
    expect(await act(now.opened.root)).toEqual(oldSeen);
    expect(reasons).toEqual(['금액이 틀림', '금액이 틀림']);
  });
});
