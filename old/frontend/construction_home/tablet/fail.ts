/** 태블릿 작업 화면의 시공 불가 처리. */

import { postData, Refused } from '../../shell/api';
import type { RefusalText } from '../../shell/api';
import { askReason } from '../../shell/bridges/reason-sheet';
import { orderUrl } from '../gate/save';

/** 서버가 받는 까닭. 창에 보이는 차례와 같다. */
const FAIL_REASONS = [
  { code: 'drawing_error', label: '도면 오류' },
  { code: 'measurement_error', label: '실측 오류' },
  { code: 'product_defect', label: '제품 불량' },
  { code: 'site_issue', label: '현장 문제' },
];

const refusalText: RefusalText = (_, body) => {
  if (!body) return '서버 응답 형식 오류';
  return String(body.error || body.message || '시공 불가 처리 실패');
};

async function saveFail(orderId: string, reason: string, detail: string): Promise<void> {
  try {
    await postData(orderUrl(orderId, 'construction/fail'), { reason, detail }, refusalText);
    window.location.reload();
  } catch (error) {
    if (error instanceof Refused) {
      window.alert(error.message);
      return;
    }
    console.error('시공 불가를 보내지 못했습니다.', error);
    window.alert('시공 불가 처리 중 오류가 발생했습니다.');
  }
}

/** 까닭을 받아 시공 불가로 보낸다. 받아들여지면 화면을 새로 읽는다. */
export function askFail(orderId: string | null): void {
  if (!orderId) return;
  const opened = askReason({
    title: '시공 불가 처리',
    actionLabel: '시공 불가',
    reasons: FAIL_REASONS,
    detailLabel: '상세 사유 (선택)',
    onSubmit: (reason, detail) => { if (reason) void saveFail(orderId, reason, detail); },
  });
  if (!opened) window.alert('사유 입력 창을 불러오지 못했습니다. 새로고침한 뒤 다시 시도해 주세요.');
}
