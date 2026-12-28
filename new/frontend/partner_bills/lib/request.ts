/** 거래명세서 서버에 묻고 답을 읽는다. */

export type Reply<T> = { ok: true; data: T } | { ok: false; error: string };

type Answer<T> = { success?: boolean; data?: T; error?: string } | null;

const REFUSED = '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.';

/** 보낼 것이 있으면 저장하고, 없으면 읽는다. 서버가 까닭을 주지 않으면 `refused` 를 보인다. */
export async function call<T>(url: string, body?: object, refused = REFUSED): Promise<Reply<T>> {
  let res: Response;
  try {
    res = await fetch(url, { method: body ? 'POST' : 'GET', credentials: 'same-origin',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  } catch {
    return { ok: false, error: '서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.' };
  }
  const data = await res.json().catch(() => null) as Answer<T>;
  if (!data || !data.success) return { ok: false, error: (data && data.error) || refused };
  return { ok: true, data: data.data || {} as T };
}
