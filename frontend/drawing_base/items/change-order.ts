/** 제품을 취소하거나 도면을 뺄 때 주문을 고쳐 달라고 부탁하는 일. */
import { reasonText } from '../../shell/api';
import { newKey, sendJson } from '../customer/dom';

/** 다른 화면과 라이브러리가 전역에 둔 이름. 이 파일에서 쓰는 만큼만 적는다. */
const page = window as unknown as {
  /** 주문 화면이 마지막으로 읽은 주문의 판 번호. */
  __erpLastMutationVersion?: number;
};

/** 주문 화면이 마지막으로 읽은 판 번호. 모르면 빈 글이다. */
export function lastVersion(): string {
  return typeof page.__erpLastMutationVersion === 'number' ? String(page.__erpLastMutationVersion) : '';
}

/** 고치지 못했으면 까닭을 돌려주고, 고쳤으면 빈 글을 돌려준다. `version` 을 주면 그새 주문이 바뀌었을 때 서버가 거절한다. */
export async function changeOrder(url: string, body: object, version: string, keyPrefix: string): Promise<string> {
  const headers: Record<string, string> = { 'Idempotency-Key': newKey(keyPrefix) };
  if (version) headers['If-Match'] = version;
  try {
    const { data, status } = await sendJson(url, body, headers);
    return data?.success ? '' : reasonText(data?.error) || `HTTP ${status}`;
  } catch (error) {
    return error instanceof Error && error.message ? error.message : '네트워크 오류';
  }
}

export function reloadWithToast(text: string): void {
  if (typeof window.fomsShowToast === 'function') window.fomsShowToast(text);
  window.location.reload();
}
