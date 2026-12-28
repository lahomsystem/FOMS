/** [전달 취소]. 고객에게 이미 보낸 도면이면 경고 창을 먼저 연다. */
import { ask } from '../../shell/hub';
import { hasStarted } from '../cards/start-once';
import { byId, type Detail } from './page';
import { saveAndReopen } from './save';

/** 경고 창을 열었으면 참이다. 창의 단추를 맡은 스크립트가 실리지 않았으면 열지 않는다. 열어도 눌리지 않기 때문이다. */
function openWarning(button: HTMLElement | null): boolean {
  if (!hasStarted('__FOMS_DRAWING_URGENT_PC_BOUND')) return false;
  return Boolean(ask<(button: HTMLElement | null) => boolean>('fomsDrawingCancelWarn')?.(button));
}

export async function cancelTransfer({ orderId }: Detail): Promise<void> {
  const button = byId('btn-cancel-transfer');
  if (openWarning(button)) return;
  const warning = button?.getAttribute('data-customer-sent-text-pc') || button?.getAttribute('data-customer-sent-text-mobile');
  if (!window.confirm(warning || '전달 취소 시 최신 전달본 파일과 이력이 함께 정리됩니다. 진행할까요?')) return;
  await saveAndReopen(() => fetch(`/api/orders/${orderId}/cancel-transfer`, { method: 'POST' }), orderId, 'timeline', {
    done: '전달 취소 완료', refused: '전달 취소 실패', cut: '전달 취소 중 오류가 발생했습니다.',
  });
}
