import { expect, onTestFinished, test, vi } from 'vitest';
import panel from '../../../templates/partner_portal/partials/push_panel.html?raw';
import { need, plainHtml, press, textOf, textsOf } from '../support/screen';
import { json, page, startServer } from '../support/server';
import type { Server } from '../support/server';

const MESSAGE = '[data-pp-push-msg]';
const ENABLE = '[data-pp-push-enable]';
const TEST = '[data-pp-push-test]';
const DISABLE = '[data-pp-push-disable]';
const KEY = 'GET /erp/api/notifications/push/vapid-public-key';
const SUBSCRIBE = 'POST /erp/api/notifications/push/subscribe';
const REMOVE = 'DELETE /erp/api/notifications/push/subscribe';
const SEND_TEST = 'POST /erp/api/notifications/push/test';
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)';

interface Device {
  /** 알림을 받을 수 있는 브라우저인지. */
  able?: boolean;
  permission?: NotificationPermission;
  /** 물었을 때 고르는 답. */
  answer?: NotificationPermission;
  subscribed?: boolean;
  agent?: string;
}

async function openPanel({ able = true, permission = 'default', answer = 'granted', subscribed = false, agent = 'Android' }: Device = {}) {
  const root = document.createElement('div');
  root.innerHTML = `<button data-pp-push-toggle aria-expanded="false"><span data-pp-push-label></span></button>${plainHtml(panel)}`;
  document.body.append(root);
  const subscription = { endpoint: 'https://push.test/1', toJSON: () => ({ endpoint: 'https://push.test/1', keys: { auth: 'a' } }), unsubscribe: vi.fn(async () => true) };
  const pushManager = { getSubscription: async () => (subscribed ? subscription : null), subscribe: vi.fn(async () => subscription) };
  const serviceWorker = { register: async () => ({ pushManager }), getRegistration: async () => ({ pushManager }) };
  vi.stubGlobal('navigator', { userAgent: agent, ...(able && { serviceWorker }) });
  vi.stubGlobal('matchMedia', () => ({ matches: false }));
  if (able) {
    vi.stubGlobal('PushManager', class {});
    vi.stubGlobal('Notification', { permission, requestPermission: async () => answer });
  }
  onTestFinished(() => { root.remove(); vi.unstubAllGlobals(); });
  const server: Server = startServer();
  server.on(KEY, () => json({ success: true, data: { public_key: 'AQI_' } }));
  const { bindPush } = await import('../../../frontend/partner_portal/shell/push');
  await bindPush(root);
  return { root, server, subscription, pushManager };
}

const shownButtons = (root: HTMLElement) => [ENABLE, TEST, DISABLE].filter((selector) => !need(root, selector).hidden);

test('종 단추로 판을 펴고 접는다', async () => {
  const { root } = await openPanel();
  await press(root, '[data-pp-push-toggle]');
  expect(need(root, '[data-pp-push-panel]').hidden).toBe(false);
  expect(need(root, '[data-pp-push-toggle]').getAttribute('aria-expanded')).toBe('true');
  await press(root, '[data-pp-push-toggle]');
  expect(need(root, '[data-pp-push-panel]').hidden).toBe(true);
});

test('알림을 켜면 이 기기를 서버에 올리고 켜짐으로 바뀐다', async () => {
  const { root, server, pushManager } = await openPanel();
  expect(shownButtons(root)).toEqual([ENABLE]);
  server.on(SUBSCRIBE, () => json({ success: true, data: null }));
  await press(root, ENABLE);
  expect(pushManager.subscribe).toHaveBeenCalledWith({ userVisibleOnly: true, applicationServerKey: new Uint8Array([1, 2, 63]) });
  expect(server.sentTo(SUBSCRIBE)[0]!.body).toEqual({
    endpoint: 'https://push.test/1', keys: { auth: 'a' }, platform: 'android', browser: 'partner', permission_state: 'granted',
  });
  expect(textOf(root, '[data-pp-push-label]')).toBe('알림 켜짐');
  expect(shownButtons(root)).toEqual([TEST, DISABLE]);
});

test('켜지 못하면 다시 눌러 달라고 하고, 직원이 거절했으면 그 글을 보이지 않는다', async () => {
  const failed = await openPanel();
  failed.server.on(SUBSCRIBE, () => page(500));
  await press(failed.root, ENABLE);
  expect(textOf(failed.root, MESSAGE)).toBe('알림을 켜지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
  const refused = await openPanel({ answer: 'denied' });
  await press(refused.root, ENABLE);
  expect(textOf(refused.root, MESSAGE)).toBe('이 기기에서 알림을 켜면 협력사 주문에 할 일이 생길 때 바로 알려 드립니다.');
  expect(refused.server.requests).toEqual([]);
});

test('알림을 끄면 서버가 거절해도 이 기기에서는 끊는다', async () => {
  const { root, server, subscription } = await openPanel({ permission: 'granted', subscribed: true });
  expect(shownButtons(root)).toEqual([TEST, DISABLE]);
  server.on(REMOVE, () => page(500));
  await press(root, DISABLE);
  expect(server.sentTo(REMOVE)[0]!.body).toEqual({ endpoint: 'https://push.test/1' });
  expect(subscription.unsubscribe).toHaveBeenCalled();
  expect(textOf(root, '[data-pp-push-label]')).toBe('알림 받기');
});

test('시험 알림은 간 것과 못 간 것과 실패를 다르게 알린다', async () => {
  const { root, server } = await openPanel({ permission: 'granted', subscribed: true });
  server.on(SEND_TEST, () => json({ success: true, data: { sent: 1 } }));
  await press(root, TEST);
  expect(textOf(root, MESSAGE)).toBe('시험 알림을 보냈습니다. 잠시 뒤 이 기기에 알림이 뜨는지 봐 주세요.');
  server.on(SEND_TEST, () => json({ success: true, data: { sent: 0 } }));
  await press(root, TEST);
  expect(textOf(root, MESSAGE)).toBe('시험 알림을 보내지 못했습니다. 알림을 껐다가 다시 켜 주세요.');
  server.on(SEND_TEST, () => page(500));
  await press(root, TEST);
  expect(textOf(root, MESSAGE)).toBe('시험 알림을 보내지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
});

test('알림을 받을 수 없으면 까닭과 푸는 길을 알려 준다', async () => {
  const blocked = await openPanel({ permission: 'denied' });
  expect(textOf(blocked.root, MESSAGE)).toContain('이 기기에서 알림이 막혀 있습니다.');
  const old = await openPanel({ able: false });
  expect(textOf(old.root, MESSAGE)).toBe('이 브라우저는 알림을 받을 수 없습니다. 크롬이나 사파리(홈 화면 앱)로 열어 주세요.');
  expect(shownButtons(old.root)).toEqual([]);
});

test('아이폰은 홈 화면에 추가하는 차례를 보여 준다', async () => {
  const { root } = await openPanel({ able: false, agent: IPHONE });
  expect(textOf(root, MESSAGE)).toBe('아이폰은 홈 화면에 추가한 뒤에 알림을 켤 수 있습니다.');
  expect(textsOf(root, '[data-pp-push-steps] li')).toHaveLength(3);
  expect(shownButtons(root)).toEqual([]);
});
