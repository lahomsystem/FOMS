/** 알림 받기 판. PC 머리줄과 휴대폰 위 줄에 하나씩 있어 칸마다 따로 묶는다. */
import { need } from '../statement/dom';
import { currentSubscription, isIos, openedAsApp, sendTest, subscribe, supported, unsubscribe } from './push-device';

const HOME_SCREEN_STEPS = [
  '사파리 아래쪽 공유 버튼(네모에 위쪽 화살표)을 누르세요.',
  "목록에서 '홈 화면에 추가'를 누르세요.",
  "홈 화면에 생긴 '협력사 주문'으로 다시 열고 '알림 받기'를 누르세요.",
];

function say(root: HTMLElement, text: string, steps: readonly string[] = []): void {
  need(root, '[data-pp-push-msg]').textContent = text;
  const list = need(root, '[data-pp-push-steps]');
  list.textContent = '';
  list.append(...steps.map((step) => {
    const item = document.createElement('li');
    item.textContent = step;
    return item;
  }));
  list.hidden = !steps.length;
}

/** 꺼져 있을 때의 글. 켤 수 없는 기기면 왜 안 되는지와 푸는 길을 알려 준다. */
function sayOff(root: HTMLElement): void {
  if (supported()) {
    say(root, window.Notification.permission === 'denied'
      ? '이 기기에서 알림이 막혀 있습니다. 브라우저 설정 → 사이트 설정 → 알림에서 이 사이트를 허용한 뒤 다시 눌러 주세요.'
      : '이 기기에서 알림을 켜면 협력사 주문에 할 일이 생길 때 바로 알려 드립니다.');
  } else if (isIos() && !openedAsApp()) {
    say(root, '아이폰은 홈 화면에 추가한 뒤에 알림을 켤 수 있습니다.', HOME_SCREEN_STEPS);
  } else {
    say(root, '이 브라우저는 알림을 받을 수 없습니다. 크롬이나 사파리(홈 화면 앱)로 열어 주세요.');
  }
}

function render(root: HTMLElement, on: boolean): void {
  need(root, '[data-pp-push-label]').textContent = on ? '알림 켜짐' : '알림 받기';
  root.classList.toggle('pp-push--on', on);
  need(root, '[data-pp-push-enable]').hidden = on || !supported();
  need(root, '[data-pp-push-test]').hidden = !on;
  need(root, '[data-pp-push-disable]').hidden = !on;
  if (on) say(root, '이 기기로 도면 확인 차례 · 시공일 · AS 방문 · 시공 끝 알림이 옵니다.');
  else sayOff(root);
}

async function enable(root: HTMLElement): Promise<void> {
  say(root, '알림을 켜는 중…');
  try {
    const allowed = await window.Notification.requestPermission() === 'granted';
    if (allowed) await subscribe();
    render(root, allowed);
  } catch {
    render(root, false);
    say(root, '알림을 켜지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
  }
}

async function disable(root: HTMLElement): Promise<void> {
  await unsubscribe();
  render(root, false);
}

async function test(root: HTMLElement): Promise<void> {
  try {
    say(root, await sendTest()
      ? '시험 알림을 보냈습니다. 잠시 뒤 이 기기에 알림이 뜨는지 봐 주세요.'
      : '시험 알림을 보내지 못했습니다. 알림을 껐다가 다시 켜 주세요.');
  } catch {
    say(root, '시험 알림을 보내지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
  }
}

export async function bindPush(root: HTMLElement): Promise<void> {
  const toggle = need(root, '[data-pp-push-toggle]');
  const panel = need(root, '[data-pp-push-panel]');
  toggle.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    toggle.setAttribute('aria-expanded', String(!panel.hidden));
  });
  need(root, '[data-pp-push-enable]').addEventListener('click', () => enable(root));
  need(root, '[data-pp-push-disable]').addEventListener('click', () => disable(root));
  need(root, '[data-pp-push-test]').addEventListener('click', () => test(root));
  const subscription = await currentSubscription().catch(() => null);
  render(root, Boolean(subscription) && window.Notification.permission === 'granted');
}
