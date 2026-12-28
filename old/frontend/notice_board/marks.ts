/** 공지를 읽었거나 확인했다고 서버에 남기고, 화면의 안 읽음 수를 고친다. */

interface Answer<T> {
  success?: boolean;
  data?: T | null;
  error?: string | null;
}

/** `gone` 은 그새 지웠거나 기간이 끝났거나 받는 사람이 바뀐 공지다. 다시 보내도 받아들여지지 않는다. */
export type Marked<T> = { ok: true; data: Partial<T> } | { ok: false; gone: true };

/** 메뉴의 안 읽음 수는 0 이면 숨기고, 공지 목록 위의 수는 0 도 그대로 보인다. */
export function setBadges(count: unknown): void {
  const n = Number(count) || 0;
  document.querySelectorAll<HTMLElement>('[data-foms-notice-unread]').forEach(function (el) {
    el.textContent = n > 99 ? '99+' : String(n);
    el.hidden = n <= 0;
  });
  document.querySelectorAll('[data-foms-notice-unread-count]').forEach(function (el) {
    el.textContent = String(n);
  });
}

/** 화면이 준 주소의 0 자리에 공지 번호를 넣는다. */
export function idUrl(template: string | null, id: string | number | null): string {
  return String(template || '').replace('/0/', '/' + encodeURIComponent(String(id)) + '/');
}

/** 끊겼거나 서버가 고장 났을 때만 던진다. 던진 오류의 글은 공지 창에 그대로 보인다. */
export async function postJson<T>(url: string): Promise<Marked<T>> {
  const resp = await fetch(url, { method: 'POST', credentials: 'same-origin', headers: { Accept: 'application/json' } });
  let data: Answer<T> | null = null;
  try { data = await resp.json(); } catch (e) { data = null; }
  if (resp.ok && data && data.success) return { ok: true, data: data.data || {} };
  if (resp.status >= 400 && resp.status < 500) return { ok: false, gone: true };
  throw new Error((data && data.error) || '저장하지 못했습니다. 다시 눌러 주세요.');
}
