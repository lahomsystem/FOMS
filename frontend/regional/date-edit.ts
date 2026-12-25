/** 날짜 칸을 저장하고, 상차일이 바뀌면 상태를 맞춘다. */
import { applyShippingDateColors } from './row-colors';
import { updateOrderStatus } from './status-check';

/**
 * 상차일 저장 직후 status 를 섹션과 맞춘다(섹션=상태 개편의 상태 기록 지점).
 *
 * 미래·오늘 상차일 → SHIPPED_PENDING(상차 예정 알림), 경과 → SCHEDULED(설치 예정).
 * 빈 값이면 판정 근거가 없으므로 상태를 건드리지 않는다. AS 접수 행은 AS 축이라
 * 제외한다. 저장은 완료 버튼과 같은 canonical 보드 경로(field_update status)다.
 *
 * @param {string} orderId 주문 id
 * @param {string} shippingDate 저장된 상차일 (YYYY-MM-DD 또는 빈 문자열)
 * @param {HTMLElement} input 변경된 날짜 input (행 판정용)
 */
function syncStatusToShippingDate(orderId, shippingDate, input) {
    const row = input && input.closest ? input.closest('tr') : null;
    // 완료된 주문 칸은 상차일만 고친다 — 서버가 완료 주문에 물류 값을 다시 찍는 쓰기를 막는다(2026-12-21).
    if (row && (row.classList.contains('as-order-row') || row.closest('#section-completed'))) {
        setTimeout(() => location.reload(), 500);
        return;
    }
    const value = (shippingDate || '').trim();
    if (!value) {
        setTimeout(() => location.reload(), 500);
        return;
    }
    const today = window.ERPUtils.safeJsonParse(document.querySelector('.regional-dashboard').dataset.board, {}).today;
    const target = value < today ? 'SCHEDULED' : 'SHIPPED_PENDING';
    updateOrderStatus(orderId, target, target === 'SCHEDULED' ? '설치 예정' : '상차예정');
}

// 날짜 필드 직접 수정 기능
const bindDateInput = input => {
    input.addEventListener('change', function(e) {
        const orderId = e.target.dataset.orderId;
        const field = e.target.dataset.field;
        const value = e.target.value;

        // 상차일 변경 시 페이지 전체 상차일 배경색 즉시 재적용(전역 재색칠)
        // (화면 input.value 기준 재색칠 — 서버 저장 완료 대기 불필요)
        if (field === 'shipping_scheduled_date') {
            applyShippingDateColors();
        }

        fetch('/api/update_order_field', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                order_id: orderId,
                field_name: field,
                new_value: value
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // 성공 피드백 (예: 잠시 배경색 변경)
                e.target.style.backgroundColor = '#d4edda'; // 연한 녹색

                if (field === 'shipping_scheduled_date') {
                    // 섹션 이동 = 상태 기록. 상차일이 곧 섹션을 정하므로(미래=상차 예정
                    // 알림, 경과=설치 예정) 저장 직후 같은 canonical 보드 경로로 status 도
                    // 맞춘다. 서버 GET 렌더에서 쓰지 않는 이유는 read 경로 직접 쓰기가
                    // canonical 전이 엔진을 우회하기 때문(test_state_guard 차단).
                    // AS 접수건은 AS 축이라 건드리지 않는다.
                    syncStatusToShippingDate(orderId, value, e.target);
                    return;
                }

                setTimeout(() => {
                    e.target.style.backgroundColor = '';
                }, 1500);
            } else {
                // 실패 피드백
                alert('오류: ' + data.message);
                e.target.style.backgroundColor = '#f8d7da'; // 연한 빨간색
                 setTimeout(() => {
                    e.target.style.backgroundColor = '';
                }, 2000);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('네트워크 오류가 발생했습니다.');
        });
    });
};
