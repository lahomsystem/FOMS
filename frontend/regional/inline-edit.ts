/** 표 안에서 고친 칸을 저장한다. */

// 인라인 편집 이벤트 처리 (상차완료 섹션 등)
const inlineEditInputs = document.querySelectorAll('.inline-edit');

function bindInlineEdit(input) {
    let originalValue = input.value;
    
    input.addEventListener('focus', function() {
        originalValue = this.value;
    });
    
    input.addEventListener('blur', function() {
        if (this.value !== originalValue) {
            updateOrderFieldInline(this);
        }
    });
    
    input.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            this.blur();
        }
    });
    
    // select(시공 구분 등): 변경 즉시 저장. status 선택자는 2026-08-07 개편에서
    // 제거됐다(섹션=상태·뱃지 표기) — 전이는 완료/AS완료 버튼과 체크리스트 승격만.
    if (input.tagName.toLowerCase() === 'select') {
        input.addEventListener('change', function() {
            if (this.value === originalValue) return;
            originalValue = this.value; // blur 이중제출 방지
            updateOrderFieldInline(this);
        });
    }
}

function updateOrderFieldInline(input) {
    const orderId = input.dataset.orderId;
    const field = input.dataset.field;
    const value = input.value.trim();

    // 시각적 피드백
    input.style.backgroundColor = '#fff3cd';
    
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
            input.style.backgroundColor = '#d4edda';
            
            // 성공 메시지 표시
            showToast(`주문 #${orderId}의 ${getFieldDisplayName(field)}이 성공적으로 업데이트되었습니다.`, 'success');

            if (field === 'construction_type' || field === 'shipping_scheduled_date' || field === 'status') {
                setTimeout(() => {
                    location.reload();
                }, 500);
                return;
            }
            
            setTimeout(() => {
                input.style.backgroundColor = '';
            }, 2000);
        } else {
            input.style.backgroundColor = '#f8d7da';
            showToast(`오류: ${data.message}`, 'error');
            
            setTimeout(() => {
                input.style.backgroundColor = '';
            }, 2000);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        input.style.backgroundColor = '#f8d7da';
        showToast('서버 통신 중 오류가 발생했습니다.', 'error');
        
        setTimeout(() => {
            input.style.backgroundColor = '';
        }, 2000);
    });
}

// 필드명을 한글로 변환하는 함수
function getFieldDisplayName(field) {
    const fieldNames = {
        'completion_date': '설치완료일',
        'construction_type': '시공 구분',
        'status': '상태',
        'manager_name': '담당자',
        'scheduled_date': '설치예정일',
        'shipping_scheduled_date': '상차예정일'
    };
    return fieldNames[field] || field;
}

// 토스트 메시지 표시 함수
function showToast(message, type = 'info') {
    // 기존 토스트가 있다면 제거
    const existingToast = document.querySelector('.toast-container');
    if (existingToast) {
        existingToast.remove();
    }
    
    // 토스트 HTML 생성
    const toastHTML = `
        <div class="toast-container position-fixed top-0 end-0 p-3">
            <div class="toast ${type === 'success' ? 'bg-success' : 'bg-danger'} text-white" role="alert">
                <div class="toast-body">
                    ${message}
                </div>
            </div>
        </div>
    `;
    
    // DOM에 추가
    document.body.insertAdjacentHTML('beforeend', toastHTML);
    
    // 토스트 표시
    const toastElement = document.querySelector('.toast');
    const toast = new bootstrap.Toast(toastElement);
    toast.show();
    
    // 3초 후 자동 제거
    setTimeout(() => {
        const container = document.querySelector('.toast-container');
        if (container) {
            container.remove();
        }
    }, 3000);
}
