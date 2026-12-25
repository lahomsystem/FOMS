/** 휴대폰 현황판의 자료를 받아 온다. */

interface Answer<T> {
  success?: boolean;
  data?: T | null;
}

export function getJson<T>(url: string): Promise<T> {
  return fetch(url, { headers: { 'X-Requested-With': 'fetch' }, credentials: 'same-origin' })
    .then(function (res) { return res.json() as Promise<Answer<T> | null>; })
    .then(function (res) {
      if (!res || !res.success || !res.data) {
        throw new Error('mobile-tower load failed');
      }
      return res.data;
    });
}

/** 받지 못하면 보던 화면을 그대로 두고 콘솔에만 남긴다. */
export function warn(url: string): void {
  if (window.console && window.console.warn) {
    window.console.warn('[mobile-tower] load failed', url);
  }
}
