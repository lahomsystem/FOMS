/** 시공 시작과 시공 불가. 창 없이 묻고 바로 보낸다. */

import { askReason } from '../../shell/bridges/reason-sheet';
import { orderUrl } from '../gate/save';
import { postJson, postOrOverride } from './override';
import type { Answer } from './override';

/** 서버가 받는 까닭. 창에 보이는 차례와 같다. */
const FAIL_REASONS = [
  { code: 'drawing_error', label: '도면 오류' },
  { code: 'measurement_error', label: '실측 오류' },
  { code: 'product_defect', label: '제품 불량' },
  { code: 'site_issue', label: '현장 문제' },
];

export async function startConstruction(orderId: string): Promise<void> {
  if (!window.confirm('시공을 시작하시겠습니까? (로그가 기록됩니다)')) return;
  try {
    const answer = await postOrOverride(orderUrl(orderId, 'construction/start'));
    if (answer.success) {
      window.alert(answer.message);
      window.location.reload();
    } else {
      window.alert(`오류: ${String(answer.message || answer.error || '시공 시작에 실패했습니다.')}`);
    }
  } catch (error) {
    console.error('시공 시작을 보내지 못했습니다.', error);
    window.alert('처리 중 오류가 발생했습니다.');
  }
}

async function saveFail(orderId: string, reason: string, detail: string): Promise<void> {
  try {
    const response = await postJson(orderUrl(orderId, 'construction/fail'), { reason, detail });
    const answer = await response.json().catch(() => ({ message: '서버 응답 형식 오류' })) as Answer | null;
    if (answer?.success) {
      window.alert(answer.message || '시공 불가로 처리했습니다.');
      window.location.reload();
    } else {
      window.alert(`오류: ${String(answer?.error || answer?.message || '시공 불가 처리 실패')}`);
    }
  } catch (error) {
    console.error('시공 불가를 보내지 못했습니다.', error);
    window.alert('시공 불가 처리 중 오류가 발생했습니다.');
  }
}

/** 까닭을 받아 시공 불가로 보낸다. 태블릿 작업 화면과 달리 처리한 뒤에도 알림을 띄운다. */
export function askWorkFail(orderId: string): void {
  const opened = askReason({
    title: '시공 불가 처리',
    actionLabel: '시공 불가',
    reasons: FAIL_REASONS,
    detailLabel: '상세 사유 (선택)',
    onSubmit: (reason, detail) => { void saveFail(orderId, reason, detail); },
  });
  if (!opened) window.alert('사유 입력 창을 불러오지 못했습니다. 새로고침한 뒤 다시 시도해 주세요.');
}
