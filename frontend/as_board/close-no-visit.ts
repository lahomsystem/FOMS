/** 방문 없이 종료 단추. 까닭을 받아 방문하지 않고 AS 를 완료로 닫는다. */
import { askEndReason, closeHostModal, listenEndButton, sendEnd, type EndRequest } from './as-end';

const REQUEST: EndRequest = {
  path: 'close-no-visit',
  tooLong: (max) => '종료 사유는 ' + max + '자까지 적을 수 있어요.',
  failText: 'AS 를 방문 없이 종료하지 못했습니다.',
};

/** AS 목록 줄에서는 단추가 아니라 줄(tr)이 주문 번호를 든다. */
function orderIdOf(button: HTMLElement): number {
  const host = button.hasAttribute('data-order-id') ? button : button.closest('[data-order-id]');
  const id = parseInt((host && host.getAttribute('data-order-id')) || '', 10);
  return id > 0 ? id : 0;
}

/** 방문일(YYYY-MM-DD)을 M/D 로. 날짜 꼴이 아니면 빈 글. */
function visitLabel(button: HTMLElement): string {
  const m = /^\d{4}-(\d{1,2})-(\d{1,2})/.exec(button.getAttribute('data-visit-date') || '');
  return m ? parseInt(m[1]!, 10) + '/' + parseInt(m[2]!, 10) : '';
}

/** 사유 창 위 안내 글. **굵게** · 줄바꿈은 공용 사유 시트가 풀어 그린다. */
function noticeText(visit: string): string {
  const first = '방문하지 않고 이 AS 를 **완료**로 닫습니다.';
  const money = '**시공비 목록에는 들어가지 않습니다.**';
  if (!visit) return first + '\n' + money;
  return first + '\n적어 둔 방문일(' + visit + ')은 기록으로만 남고, ' + money;
}

function askThenClose(button: HTMLButtonElement, orderId: number, visit: string): void {
  const notice = noticeText(visit);
  const sheet = {
    title: '방문 없이 종료',
    actionLabel: '방문 없이 종료',
    notice,
    reasons: null,
    detailLabel: '종료 사유',
    detailPlaceholder: '예) 고객이 직접 고쳤습니다 · 전화로 안내하고 끝났습니다',
    requireDetail: true,
  };
  const asked = { prompt: notice.replace(/\*\*/g, '') + '\n\n종료 사유를 적어 주세요.', empty: '종료 사유를 적어 주세요.' };
  askEndReason(sheet, asked, (reason) => { void sendEnd(button, orderId, reason, REQUEST); });
}

export function listenCloseNoVisit(): void {
  listenEndButton({
    oldMark: '__FOMS_AS_CLOSE_NO_VISIT_BOUND',
    selector: '[data-erp-as-close-no-visit]',
    orderIdOf,
    run: (button, orderId) => {
      const visit = visitLabel(button);
      closeHostModal(button, () => askThenClose(button, orderId, visit));
    },
  });
}
