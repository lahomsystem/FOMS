/** 주문 화면의 'AS 접수' 와 'AS 접수 수정' 단추를 묶는다. */
import { erpOpenAsReceiveModal, savedStage } from './as-receive';
import { erpSetStatus } from './notice';
import { erpResolveCurrentOrderId } from './order-id';

interface OpenButton {
    selector: string;
    /** 이미 묶은 단추에 남기는 표시. */
    mark: 'erpAsReceiveBound' | 'erpAsReregisterBound';
    reregister: boolean;
    failed: string;
    opened: string;
}

const OPEN_BUTTONS: OpenButton[] = [
    {
        selector: '[data-erp-as-receive-open]',
        mark: 'erpAsReceiveBound',
        reregister: false,
        failed: 'AS 접수 화면을 열 수 없습니다.',
        opened: 'AS 접수 내용을 입력해주세요.',
    },
    {
        selector: '[data-erp-as-reregister-open]',
        mark: 'erpAsReregisterBound',
        reregister: true,
        failed: 'AS 접수 수정 화면을 열 수 없습니다.',
        opened: '수정할 AS 접수 내용을 확인해주세요.',
    },
];

function openFrom(button: HTMLElement, { reregister, failed, opened }: OpenButton): void {
    if (!window.__erpStructuredLoadSucceeded) {
        alert('주문 정보를 불러온 뒤 다시 시도해주세요.');
        return;
    }
    const targetId = parseInt(button.dataset.orderId || '', 10) || erpResolveCurrentOrderId();
    if (!erpOpenAsReceiveModal(targetId, savedStage(), { reregister })) {
        alert(failed);
        return;
    }
    erpSetStatus(opened);
}

export function bindOpenButtons(): void {
    OPEN_BUTTONS.forEach(function (kind) {
        document.querySelectorAll<HTMLElement>(kind.selector).forEach(function (button) {
            if (button.dataset[kind.mark] === '1') return;
            button.dataset[kind.mark] = '1';
            button.addEventListener('click', () => openFrom(button, kind));
        });
    });
}
