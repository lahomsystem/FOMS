/** 알림을 고치는 요청에 우리 화면에서 보냈다는 표시를 붙인다. 서버는 이 표시가 없는 요청을 거절한다. */

const HEADER = 'X-FOMS-Notification-Write';

/** `fetch` 와 같다. 표시와 로그인 정보를 더해 보낸다. */
export function writeFetch(url: string, options?: RequestInit | null): Promise<Response> {
  const headers = new Headers(options?.headers || {});
  headers.set(HEADER, '1');
  return window.fetch(url, { ...options, headers, credentials: 'same-origin' });
}
