/** 확인과 문의를 서버로 보낸다. 실패도 던지지 않고 협력사가 읽을 글로 돌려준다. */
import { postData, reasonOf, reasonText } from '../../shell/api';

export type Sent<T> = { ok: true; data: T | null } | { ok: false; message: string };

export async function post<T>(url: string, body: object = {}): Promise<Sent<T>> {
  try {
    const refusal = (_: Response, answer: { error?: unknown } | null) => reasonText(answer?.error) || '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.';
    return { ok: true, data: await postData<T>(url, body, refusal) };
  } catch (error) {
    return { ok: false, message: reasonOf(error, '보내지 못했습니다. 인터넷 연결을 확인해 주세요.') };
  }
}
