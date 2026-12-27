/** 상차 · 설치 예정 · 완료 묶음을 시공 구분으로 거르고, 완료 묶음을 펴고 접는다. 거르기 단추는 모두 여기서 단다. */
import { byConstructionType, filterRows, toggleConstructionType, toggleMeasurementStatus } from './filter-pending';
import type { Press } from './filter-pending';

function toggleCompletedOrders(): void {
    const section = document.getElementById('completed-orders-section') as HTMLElement;
    const icon = document.getElementById('toggle-icon') as HTMLElement;
    const text = document.getElementById('toggle-text') as HTMLElement;
    const opening = section.style.display === 'none';

    section.style.display = opening ? 'block' : 'none';
    icon.classList.toggle('fa-eye', !opening);
    icon.classList.toggle('fa-eye-slash', opening);
    text.innerText = opening ? '숨기기' : '보이기';
}

function toggleScheduledConstructionType(press: Press): void {
    filterRows(press, { ...byConstructionType(press), icon: 'fa-calendar-check', name: '설치 예정' });
}

function toggleShippingConstructionType(press: Press): void {
    filterRows(press, {
        ...byConstructionType(press), icon: 'fa-shipping-fast', name: '상차 예정 알림',
        empty: { id: 'empty-shipping-construction-message', columns: 11, text: `${press.choice} 상차 예정이 없습니다.` },
    });
}

function toggleCompletedConstructionType(press: Press): void {
    filterRows(press, {
        ...byConstructionType(press), icon: 'fa-check-circle', name: '완료된 주문',
        empty: { id: 'empty-completed-construction-message', columns: 12, text: `완료된 ${press.choice} 주문이 없습니다.` },
    });
}

/** 단추의 `data-regional-filter` 마다 할 일. */
const FILTERS: Record<string, (press: Press) => void> = {
    measurement: toggleMeasurementStatus,
    pending: toggleConstructionType,
    shipping: toggleShippingConstructionType,
    scheduled: toggleScheduledConstructionType,
    completed: toggleCompletedConstructionType,
};

/** 거르기 단추와 완료 묶음 접기 단추를 화면 뿌리에 단다. 뿌리와 함께 사라져 거둘 것이 없다. */
export function startFilters(root: HTMLElement): void {
    root.addEventListener('click', ({ target }) => {
        if (!(target instanceof HTMLElement)) return;
        if (target.closest('[data-regional-fold]')) toggleCompletedOrders();
        const button = target.closest<HTMLElement>('[data-regional-filter]');
        if (button) FILTERS[button.dataset.regionalFilter ?? '']?.({ button, spot: target, choice: button.dataset.choice ?? 'all' });
    });
}
