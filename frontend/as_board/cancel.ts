/** AS 접수 취소 단추. 까닭을 받아 잘못 접수한 AS 를 취소한다. */
import { askEndReason, closeHostModal, listenEndButton, sendEnd, type EndRequest } from './as-end';

const ASK_TEXT = '잘못 접수한 AS 를 취소합니다. 취소 사유를 적어 주세요.';

const REQUEST: EndRequest = {
  path: 'cancel',
  tooLong: (max) => '취소 사유는 ' + max + '자까지 적을 수 있어요.',
  failText: 'AS 접수를 취소하지 못했습니다.',
};

function orderIdOf(button: HTMLElement): number {
  const id = parseInt(button.getAttribute('data-order-id') || '', 10);
  return id > 0 ? id : 0;
}

function askThenCancel(button: HTMLButtonElement, orderId: number): void {
  const sheet = { title: 'AS 접수 취소', actionLabel: '접수 취소', reasons: null, detailLabel: '취소 사유', requireDetail: true };
  askEndReason(sheet, { prompt: ASK_TEXT, empty: '취소 사유를 적어 주세요.' }, (reason) => {
    void sendEnd(button, orderId, reason, REQUEST);
  });
}

export function listenCancel(): void {
  listenEndButton({
    oldMark: '__FOMS_AS_CANCEL_BOUND',
    selector: '[data-erp-as-cancel]',
    orderIdOf,
    run: (button, orderId) => closeHostModal(button, () => askThenCancel(button, orderId)),
  });
}
