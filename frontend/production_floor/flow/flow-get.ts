/** 지금 보는 화면과 숫자를 서버에서 다시 받는다. */

/** 연결이 끊기면 null 이다. */
export async function get(url: string, accept: string): Promise<Response | null> {
  try {
    return await fetch(url, {
      method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: accept, 'X-Requested-With': 'XMLHttpRequest' },
    });
  } catch {
    return null;
  }
}

/** 지금 주소에 `extra` 를 더한 주소. */
export function pageUrl(extra: Record<string, string>): string {
  const url = new URL(window.location.href);
  for (const [name, value] of Object.entries(extra)) url.searchParams.set(name, value);
  return url.toString();
}
