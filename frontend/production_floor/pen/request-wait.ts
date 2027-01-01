/** 수정 요청과 사진을 보내고 답을 정해진 시간만 기다린다. 답이 없어도 창이 잠긴 채로 남지 않게 한다. */

export const SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';

export interface Answer<T> {
  success?: boolean;
  data?: T;
  error?: string;
  message?: string;
}

export interface Reply<T> {
  /** 시간 안에 답이 오지 않았다. 그때 `status` 는 0 이다. */
  slow: boolean;
  status: number;
  /** 답이 JSON 이 아니면 null 이다. */
  answer: Answer<T> | null;
}

async function ask<T>(url: string, options: RequestInit): Promise<Reply<T>> {
  const response = await fetch(url, { method: 'POST', credentials: 'same-origin', ...options });
  const answer = await response.json().catch(() => null) as Answer<T> | null;
  return { slow: false, status: response.status, answer };
}

/** 연결이 끊긴 것은 그대로 던진다. 요청을 끊지 못하는 브라우저에서도 기다리는 시간은 지킨다. */
export async function post<T>(url: string, options: RequestInit, waitMs: number): Promise<Reply<T>> {
  const stop = typeof window.AbortController === 'function' ? new window.AbortController() : null;
  let clock = 0;
  const late = new Promise<Reply<T>>((resolve) => {
    clock = window.setTimeout(() => {
      resolve({ slow: true, status: 0, answer: null });
      stop?.abort();
    }, waitMs);
  });
  try {
    return await Promise.race([ask<T>(url, { ...options, ...(stop && { signal: stop.signal }) }), late]);
  } finally {
    window.clearTimeout(clock);
  }
}
