import { expect, test, vi } from 'vitest';
import { answer, cut, noted, ok, page, publicKey, pushPair, same, UA, words, type Before, type Player } from './push_old_and_new';

const ENABLE = '[data-foms-push-toggle="enable"]';
const DISABLE = '[data-foms-push-toggle="disable"]';
const TRY = '[data-foms-push-test]';
const GUIDE = '[data-foms-push-guide-toggle]';
const WRITE_OK = ok({});

const cta = (): string => document.querySelector('[data-foms-push-cta]')!.textContent!;
const step = (): string | undefined => document.querySelector('[aria-current="step"]')?.getAttribute('data-foms-push-step') ?? undefined;
const nothing = (): void => {};
const turnedOn: Before = (player) => { player.subscribed = true; player.state.subscription_active = true; };
const toasts = (player: Player): unknown[] => noted(player, '띠 글').map((line) => line[1]);
const asks = (player: Player): number => noted(player, '보냄').filter((line) => line[1] === '/erp/api/notifications/mobile-state').length;

test.each<[string, Partial<Player>, string, string | undefined]>([
  ['아이폰 사파리', { ua: UA.iphone, supported: false }, '아이폰은 홈 화면에 추가해야', 'install'],
  ['맥이라고 알리는 아이패드', { ua: UA.mac, platform: 'MacIntel', supported: false }, '아이폰은 홈 화면에 추가해야', 'install'],
  ['맥 사파리', { ua: UA.mac, platform: 'MacIntel', touch: 0, supported: false }, '이 브라우저는', undefined],
  ['아이폰 크롬', { ua: UA.iphoneChrome, supported: false }, '이 브라우저는', undefined],
  ['아이폰 파이어폭스', { ua: UA.iphoneFirefox, supported: false }, '이 브라우저는', undefined],
  ['알림을 못 받는 아이폰 홈 화면 앱', { ua: UA.iphone, standalone: true, supported: false }, '이 브라우저는', undefined],
  ['아이폰 홈 화면 앱', { ua: UA.iphone, standalone: true }, '기기 알림 켜기', 'allow'],
  ['아이폰 홈 화면 앱에서 거절함', { ua: UA.iphone, standalone: true, permission: 'denied' }, '설정 앱 → 알림', 'allow'],
  ['아이폰 사파리에서 거절함', { ua: UA.iphone, permission: 'denied' }, '먼저 홈 화면에 추가하기', 'allow'],
  ['안드로이드 크롬', { ua: UA.android }, '기기 알림 켜기', 'allow'],
  ['안드로이드 크롬에서 거절함', { ua: UA.android, permission: 'denied' }, 'Chrome에서 알림 켜기', 'allow'],
  ['설치한 안드로이드 앱에서 거절함', { ua: UA.android, standalone: true, permission: 'denied' }, '설치된 앱에서 알림 켜기', 'allow'],
  ['삼성 브라우저', { ua: UA.samsung }, '기기 알림 켜기', 'allow'],
  ['삼성 브라우저에서 거절함', { ua: UA.samsung, permission: 'denied' }, 'Chrome에서 알림 켜기', 'allow'],
  ['컴퓨터에서 거절함', { ua: UA.edge, permission: 'denied' }, '브라우저에서 알림 켜기', 'allow'],
  ['지원하지 않는 브라우저', { ua: UA.none, supported: false }, '이 브라우저는', undefined],
])('기기와 브라우저마다 같은 글이 나온다: %s', async (_, device, text, current) => {
  await same(pushPair, nothing, (player) => { Object.assign(player, device); });
  expect(cta()).toContain(text);
  expect(step()).toBe(current);
});

test('켜져 있으면 끄기와 시험 알림이 나온다', async () => {
  await same(pushPair, nothing, turnedOn);
  expect(cta()).toBe(' 기기 알림 끄기 시험 알림 받기');
  expect(step()).toBe('test');
});

test('3단계 목록이 없는 화면은 아이폰 설치 안내를 직접 그린다', async () => {
  await same(pushPair, nothing, (player) => {
    Object.assign(player, { ua: UA.iphone, supported: false });
    document.querySelector('[data-foms-push-steps]')!.remove();
  });
  expect(cta()).toContain('사파리 아래쪽 공유 버튼');
});

test.each<[string, Before]>([
  ['서버에만 구독이 남음', (player) => { player.state.subscription_active = true; }],
  ['기기에만 구독이 남음', (player) => { player.subscribed = true; }],
  ['서비스 워커가 없음', (player) => { turnedOn(player); player.worker = false; }],
  ['공용 스크립트가 없음', (player) => { turnedOn(player); delete page.fomsRegisterServiceWorker; }],
  ['구독을 찾다 깨짐', () => { page.fomsRegisterServiceWorker = async () => { throw new Error('깨짐'); }; }],
])('한쪽에만 구독이 있으면 다시 켜게 한다: %s', async (_, before) => {
  await same(pushPair, nothing, before);
  expect(cta()).toBe(' 기기 알림 켜기');
});

test.each<[string, Before]>([
  ['알림을 끈 서버', (player) => { player.state.web_push_enabled = false; }],
  ['열쇠가 없는 서버', (player) => { player.state.vapid_configured = false; }],
  ['빈 답', (player) => { player.answers.push(answer({ success: true })); }],
  ['실패 답', (player) => { player.answers.push(answer({ success: false })); }],
  ['빈 몸', (player) => { player.answers.push(answer(null)); }],
  ['오류 답', (player) => { player.answers.push(answer({}, 500)); }],
  ['끊김', (player) => { player.answers.push(cut); }],
])('상태를 모르면 자리를 숨긴다: %s', async (_, before) => {
  await same(pushPair, nothing, before);
  expect(document.querySelector<HTMLElement>('[data-foms-push-cta]')!.hidden).toBe(true);
});

test('알림 창이 없는 화면은 서버에 묻지 않는다', async () => {
  const now = await same(pushPair, (player) => player.click('#bell'), () => { document.querySelector('[data-foms-push-cta]')!.remove(); });
  expect(asks(now)).toBe(0);
});

test('켜기: 누른 바로 그 순간에 허락부터 묻는다', async () => {
  const now = await same(pushPair, async (player) => {
    player.answers.push(publicKey, WRITE_OK);
    player.state.subscription_active = true;
    player.log.push(['누름']);
    await player.click(ENABLE);
  });
  const after = words(now).slice(words(now).indexOf('누름'));
  expect(after.slice(0, 3)).toEqual(['누름', '허락 물음', `${ENABLE} 누른 바로 뒤 · 막음 true`]);
  expect(after.slice(3, 9)).toEqual(['보냄', '서비스 워커 찾음', '구독함', '쓰기 도우미', '보냄', '띠 글']);
  expect(noted(now, '구독함')).toEqual([['구독함', true, [1, 2, 3, 251, 255]]]);
  expect(toasts(now)).toEqual(['기기 알림이 켜졌습니다.']);
  expect(cta()).toContain('기기 알림 끄기');
});

test.each(Object.entries(UA))('켤 때 남기는 기기와 브라우저 이름: %s', async (_, ua) => {
  const now = await same(pushPair, async (player) => {
    player.answers.push(publicKey, WRITE_OK);
    await player.click(ENABLE);
  }, (player) => { player.ua = ua; });
  const sent = noted(now, '보냄').find((line) => String(line[1]).endsWith('/subscribe'))!;
  expect(JSON.parse((sent[2] as RequestInit).body as string)).toMatchObject({ keys: { p256dh: '가', auth: '나' }, permission_state: 'granted' });
});

test('켜기: 거절하면 상태를 두 번 묻는다', async () => {
  const now = await same(pushPair, (player) => player.click(ENABLE), (player) => { player.asked = 'denied'; });
  expect(toasts(now)).toEqual(['알림 권한이 허용되지 않았습니다.']);
  expect(asks(now)).toBe(3);
  expect(cta()).toContain('차단되어 있습니다');
});

test.each<[string, (player: Player) => void]>([
  ['허락 묻기가 깨짐', (player) => { player.asked = new Error('깨짐'); }],
  ['열쇠 오류 답', (player) => { player.answers.push(answer({}, 500)); }],
  ['열쇠 실패 답', (player) => { player.answers.push(answer({ success: false })); }],
  ['열쇠가 비어 있음', (player) => { player.answers.push(ok({})); }],
  ['열쇠 받다 끊김', (player) => { player.answers.push(cut); }],
  ['서비스 워커가 없음', (player) => { player.worker = false; player.answers.push(publicKey); }],
  ['남기기 실패', (player) => { player.answers.push(publicKey, answer({ success: false, error: '안 됨' })); }],
  ['까닭 없는 실패', (player) => { player.answers.push(publicKey, answer({ success: false })); }],
  ['남기기 오류 답', (player) => { player.answers.push(publicKey, answer({}, 403)); }],
  ['쓰기 도우미가 없음', (player) => { delete page.FOMSNotificationWrite; player.answers.push(publicKey); }],
])('켜기 실패: %s', async (_, spoil) => {
  const now = await same(pushPair, async (player) => { spoil(player); await player.click(ENABLE); });
  expect(toasts(now)).toEqual(['기기 알림 설정에 실패했습니다.']);
  expect(document.querySelector<HTMLButtonElement>('[data-foms-push-toggle]')!.disabled).toBe(false);
});

test('열쇠는 한 번만 받는다', async () => {
  const now = await same(pushPair, async (player) => {
    player.answers.push(publicKey, answer({}, 500));
    await player.click(ENABLE);
    player.answers.push(WRITE_OK);
    await player.click(ENABLE);
  });
  expect(noted(now, '보냄').filter((line) => String(line[1]).endsWith('vapid-public-key'))).toHaveLength(1);
});

test('그사이 지원하지 않게 되면 묻지 않고 안내를 그린다', async () => {
  const now = await same(pushPair, async (player) => { delete page.PushManager; await player.click(ENABLE); });
  expect(noted(now, '허락 물음')).toEqual([]);
  expect(cta()).toContain('지원하지 않습니다');
});

test.each<[string, (player: Player) => void, string]>([
  ['됨', (player) => { player.answers.push(WRITE_OK); }, '기기 알림이 꺼졌습니다.'],
  ['기기에서 못 지움', (player) => { player.unsubscribeFails = true; player.answers.push(WRITE_OK); }, '기기 알림이 꺼졌습니다.'],
  ['구독이 이미 없음', (player) => { player.subscribed = false; }, '기기 알림이 꺼졌습니다.'],
  ['서비스 워커가 없음', (player) => { player.worker = false; }, '기기 알림이 꺼졌습니다.'],
  ['서버가 거절함', (player) => { player.answers.push(answer({}, 500)); }, '기기 알림 해제에 실패했습니다.'],
])('끄기: %s', async (_, prepare, text) => {
  const now = await same(pushPair, async (player) => { prepare(player); await player.click(DISABLE); }, turnedOn);
  expect(toasts(now)).toEqual([text]);
});

test.each<[string, (player: Player) => void, string]>([
  ['보냄', (player) => { player.answers.push(ok({ sent: 1 })); }, '시험 알림을 보냈어요.'],
  ['까닭이 있는 실패', (player) => { player.answers.push(ok({ sent: 0, reason: 'no_subscription' })); }, '(no_subscription)'],
  ['까닭이 없는 실패', (player) => { player.answers.push(answer({ success: true })); }, '(알 수 없음)'],
  ['서버가 거절함', (player) => { player.answers.push(answer({}, 500)); }, '알림을 다시 켜 보세요.'],
  ['끊김', (player) => { player.answers.push(cut); }, '알림을 다시 켜 보세요.'],
  ['쓰기 도우미가 없음', () => { delete page.FOMSNotificationWrite; }, '알림을 다시 켜 보세요.'],
])('시험 알림: %s', async (_, prepare, text) => {
  const now = await same(pushPair, async (player) => { prepare(player); await player.click(TRY); }, turnedOn);
  expect(toasts(now)).toHaveLength(1);
  expect(toasts(now)[0]).toContain(text);
  expect(document.querySelector<HTMLButtonElement>(TRY)!.disabled).toBe(false);
});

test('막힌 단추와 다른 곳은 눌러도 아무 일이 없다', async () => {
  const now = await same(pushPair, async (player) => {
    for (const selector of [DISABLE, TRY]) {
      const btn = document.querySelector<HTMLButtonElement>(selector)!;
      btn.disabled = true;
      // 막힌 단추는 누름을 내보내지 않는 브라우저가 있어 안쪽 그림을 누른다.
      await player.click(`${selector} i`);
    }
    await player.click('#elsewhere');
  }, turnedOn);
  expect(noted(now, '보냄')).toHaveLength(1);
});

test('허용 방법을 펴고 접고, 종을 누르면 상태를 다시 묻는다', async () => {
  const open: boolean[] = [];
  const now = await same(pushPair, async (player) => {
    for (let i = 0; i < 2; i += 1) {
      await player.click(`${GUIDE} i`);
      open.push(!document.querySelector<HTMLElement>('[data-foms-push-guide]')!.hidden);
    }
    await player.click('#bell i');
    document.querySelector('[data-foms-push-guide]')!.remove();
    await player.click(GUIDE);
  }, (player) => { player.permission = 'denied'; });
  expect(open).toEqual([true, false, true, false]);
  expect(asks(now)).toBe(2);
});

test('돌아오면 상태를 다시 묻고, 배지는 10초에 한 번만 묻는다', async () => {
  const now = await same(pushPair, async (player) => {
    await player.comeBack('hidden');
    await player.comeBack();
    for (const at of ['14:00:09.999', '14:00:10', '14:00:19.999']) {
      vi.setSystemTime(new Date(`2026-12-16T${at}+09:00`));
      await player.comeBack();
    }
    player.permission = 'denied';
    await player.comeBack();
  });
  expect(noted(now, '배지 다시 물음')).toEqual(Array(2).fill(['배지 다시 물음', { force: true, reason: 'app-resume' }]));
  expect(asks(now)).toBe(5);
});

test('배지 숫자를 앱 아이콘에 옮긴다', async () => {
  const device = navigator as unknown as Record<string, unknown>;
  const now = await same(pushPair, (player) => {
    page.tellBadge(9);
    device.setAppBadge = (n: number) => { player.log.push(['아이콘', n]); };
    page.tellBadge(0);
    device.clearAppBadge = () => { player.log.push(['아이콘 지움']); };
    for (const count of [3, '4', 0, -1, NaN, null, Infinity]) page.tellBadge(count);
    device.setAppBadge = () => { throw new Error('막힘'); };
    page.tellBadge(1);
    delete device.setAppBadge;
    delete device.clearAppBadge;
  });
  expect(noted(now, '아이콘')).toEqual([['아이콘', 3], ['아이콘', 4]]);
  expect(noted(now, '아이콘 지움')).toHaveLength(5);
});

test.each<[string, () => void]>([
  ['없음', () => { delete page.FOMSNotificationBadge; }],
  ['함수가 없음', () => { page.FOMSNotificationBadge = {}; }],
  ['던짐', () => { const fail = (): void => { throw new Error('깨짐'); }; page.FOMSNotificationBadge = { subscribe: fail, refresh: fail }; }],
])('배지 스크립트가 이상해도 단추는 나온다: %s', async (_, before) => {
  await same(pushPair, (player) => player.comeBack(), before);
  expect(cta()).toBe(' 기기 알림 켜기');
});

test('읽는 중인 문서는 다 읽은 뒤에 시작한다', async () => {
  const now = await same(pushPair, async (player) => {
    player.log.push(['다 읽음']);
    document.dispatchEvent(new Event('DOMContentLoaded'));
    await player.settle('시작 뒤');
  }, (player) => { player.readyState = 'loading'; });
  expect(words(now).slice(0, 3)).toEqual(['실은 뒤', '다 읽음', '배지 구독']);
});

test.each<[string, () => unknown]>([
  ['옛것 뒤에 새것', async () => { pushPair.old(); await pushPair.now(); }],
  ['새것 뒤에 옛것', async () => { await pushPair.now(); pushPair.old(); }],
])('둘이 다 실려도 한 번만 돈다: %s', async (_, both) => {
  const now = await same({ old: pushPair.old, now: both }, (player) => player.click('#bell'));
  expect(asks(now)).toBe(2);
});
