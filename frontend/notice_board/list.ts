/** 공지 목록에서 펼친 공지를 읽음으로 남긴다. */
import { idUrl, postJson, setBadges } from './marks';

function isOpenedUnread(target: EventTarget | null): target is HTMLDetailsElement {
  return target instanceof HTMLDetailsElement && target.matches('[data-foms-notice-item]')
    && target.open && target.getAttribute('data-read') !== '1';
}

/** 서버가 남은 수를 주지 않으면 화면에 보이던 수에서 하나를 뺀다. */
function showRead(list: Element, item: Element, unread: number | null | undefined): void {
  item.classList.remove('is-unread');
  item.querySelector('[data-foms-notice-unread-label]')?.remove();
  const shown = Number(list.querySelector('[data-foms-notice-unread-count]')?.textContent) || 0;
  setBadges(unread ?? Math.max(shown - 1, 0));
}

async function markRead(list: Element, item: Element): Promise<void> {
  item.setAttribute('data-read', '1'); // 답을 기다리는 동안 다시 펼쳐도 또 보내지 않는다
  try {
    const url = idUrl(list.getAttribute('data-read-url'), item.getAttribute('data-notice-id'));
    const result = await postJson<{ unread: number | null }>(url);
    if (result.ok) showRead(list, item, result.data.unread);
  } catch (err) {
    item.setAttribute('data-read', '0'); // 다음에 펼칠 때 다시 남긴다
  }
}

export function bindList(list: Element): void {
  // toggle 은 위로 올라오지 않으므로 내려가는 길에서 받는다.
  list.addEventListener('toggle', function (ev) {
    if (isOpenedUnread(ev.target)) void markRead(list, ev.target);
  }, true);
}
