/**
 * AS 끝내기와 처리 취소의 저장 요청.
 * 공용 `send` 는 열쇠가 없는 요청에 열쇠를 붙이고 15초가 지나면 끊는다. 이 요청들은 그러지 않던 것이라 따로 보낸다.
 */
const NET_ERR = '인터넷 연결을 확인해 주세요.';

/** 서버의 답. 거절이면 `error` 나 `message` 에 까닭이 있다. */
export interface Answer {
  success: boolean;
  error?: string;
  message?: string;
  data?: { log_id?: string | number };
  /** 다시 접수했을 때 카카오 채널로 알렸는지. */
  channel_push?: { sent?: boolean; message?: string };
}

interface Request {
  method: 'POST' | 'PATCH' | 'DELETE';
  body?: object;
  headers?: Record<string, string>;
  /** 답을 읽지 못했을 때 보일 글. */
  unreadable: string;
}

/** 실패해도 던지지 않는다. 답에 성공인지 적혀 있으면 상태 번호와 상관없이 그 답을 그대로 돌려준다. */
export async function plainSave(url: string, { method, body, headers, unreadable }: Request): Promise<Answer> {
  try {
    const response = await fetch(url, {
      method,
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json', ...headers },
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await response.json().catch(() => null) as Answer | null;
    return data && typeof data.success === 'boolean' ? data : { success: false, error: unreadable };
  } catch {
    return { success: false, error: NET_ERR };
  }
}
