/** 휴무 신청 · 취소 · 처리를 서버로 보낸다. */
import { reasonText } from '../shell/api';

const SEND_FAILED = '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.';
const DISCONNECTED = '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.';

interface Answer {
  success?: boolean;
  /** 대개 글자지만, 서버 오류 때는 묶음(code · message)이 온다. */
  error?: unknown;
}

/** 보내고, 안 됐으면 화면에 보일 까닭을 돌려준다. 됐으면 null 이다. */
export async function send(address: string, body: object): Promise<string | null> {
  try {
    const response = await fetch(address, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const answer = await response.json() as Answer | null;
    return answer?.success ? null : reasonText(answer?.error) || SEND_FAILED;
  } catch (error) {
    console.error('휴무 요청을 보내지 못했습니다.', error);
    return DISCONNECTED;
  }
}
