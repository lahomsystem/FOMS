/** 상차 · 설치 예정 · 완료 묶음을 시공 구분으로 거르고, 완료 묶음을 펴고 접는다. */

function toggleCompletedOrders() {
    const section = document.getElementById('completed-orders-section');
    const icon = document.getElementById('toggle-icon');
    const text = document.getElementById('toggle-text');
    
    if (section.style.display === 'none') {
        section.style.display = 'block';
        icon.classList.remove('fa-eye');
        icon.classList.add('fa-eye-slash');
        text.innerText = '숨기기';
    } else {
        section.style.display = 'none';
        icon.classList.remove('fa-eye-slash');
        icon.classList.add('fa-eye');
        text.innerText = '보이기';
    }
}

function toggleScheduledConstructionType(type) {
    const scheduledSection = document.querySelector('.header-scheduled').closest('.card');
    const rows = scheduledSection.querySelectorAll('.construction-row');
    const constructionButtons = scheduledSection.querySelectorAll('button[onclick*="toggleScheduledConstructionType"]');
    
    // 시공 구분 버튼들의 active 상태 제거
    constructionButtons.forEach(btn => {
        btn.classList.remove('active');
        btn.style.backgroundColor = '';
        btn.style.borderColor = '';
        btn.style.color = '';
    });
    
    // 클릭된 버튼 활성화
    event.target.classList.add('active');
    event.target.style.backgroundColor = '#0d6efd';
    event.target.style.borderColor = '#0d6efd';
    event.target.style.color = 'white';
    
    let visibleCount = 0;
    
    rows.forEach(row => {
        const constructionType = row.dataset.constructionType;
        
        if (type === '전체') {
            row.style.display = '';
            visibleCount++;
        } else if (constructionType === type) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });
    
    // 헤더 제목 업데이트
    const headerTitle = scheduledSection.querySelector('.card-header h6');
    const totalCount = rows.length;
    
    if (type === '전체') {
        headerTitle.innerHTML = `<i class="fas fa-calendar-check me-2"></i>설치 예정 (${totalCount}건)`;
    } else {
        headerTitle.innerHTML = `<i class="fas fa-calendar-check me-2"></i>설치 예정 - ${type} (${visibleCount}/${totalCount}건)`;
    }
}

function toggleShippingConstructionType(type) {
    const shippingSection = document.querySelector('.shipping-alert-card');
    const rows = shippingSection.querySelectorAll('.construction-row');
    const buttons = shippingSection.querySelectorAll('.card-header button');
    
    // 모든 버튼의 active 상태 제거
    buttons.forEach(btn => {
        btn.classList.remove('active');
        btn.style.backgroundColor = '';
        btn.style.borderColor = '';
        btn.style.color = '';
    });
    
    // 클릭된 버튼 활성화
    event.target.classList.add('active');
    event.target.style.backgroundColor = '#0d6efd';
    event.target.style.borderColor = '#0d6efd';
    event.target.style.color = 'white';
    
    let visibleCount = 0;
    
    rows.forEach(row => {
        const constructionType = row.dataset.constructionType;
        
        if (type === 'all') {
            row.style.display = '';
            visibleCount++;
        } else if (constructionType === type) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });
    
    // 헤더 제목 업데이트
    const headerTitle = document.getElementById('shipping-alert-title');
    const totalCount = rows.length;
    
    if (type === 'all') {
        headerTitle.innerHTML = `<i class="fas fa-shipping-fast me-2"></i>상차 예정 알림 (${totalCount}건)`;
    } else {
        headerTitle.innerHTML = `<i class="fas fa-shipping-fast me-2"></i>상차 예정 알림 - ${type} (${visibleCount}/${totalCount}건)`;
    }
    
    // 빈 상태 메시지 표시/숨김
    const tableBody = shippingSection.querySelector('.construction-row').closest('tbody');
    const emptyMessage = shippingSection.querySelector('#empty-shipping-construction-message');
    
    if (visibleCount === 0) {
        if (!emptyMessage) {
            const emptyRow = document.createElement('tr');
            emptyRow.id = 'empty-shipping-construction-message';
            emptyRow.innerHTML = `
                <td colspan="11" class="text-center text-muted py-4">
                    <i class="fas fa-info-circle me-2"></i>
                    ${type === 'all' ? '상차 예정 알림이 없습니다.' : `${type} 상차 예정이 없습니다.`}
                </td>
            `;
            tableBody.appendChild(emptyRow);
        }
    } else {
        if (emptyMessage) {
            emptyMessage.remove();
                 }
     }
  }

function toggleCompletedConstructionType(type) {
    const completedSection = document.getElementById('completed-orders-section');
    const rows = completedSection.querySelectorAll('.construction-row');
    const buttons = completedSection.closest('.card').querySelectorAll('.card-header button[onclick*="toggleCompletedConstructionType"]');
    
    // 모든 버튼의 active 상태 제거
    buttons.forEach(btn => {
        btn.classList.remove('active');
        btn.style.backgroundColor = '';
        btn.style.borderColor = '';
        btn.style.color = '';
    });
    
    // 클릭된 버튼 활성화
    event.target.classList.add('active');
    event.target.style.backgroundColor = '#0d6efd';
    event.target.style.borderColor = '#0d6efd';
    event.target.style.color = 'white';
    
    let visibleCount = 0;
    
    rows.forEach(row => {
        const constructionType = row.dataset.constructionType;
        
        if (type === 'all') {
            row.style.display = '';
            visibleCount++;
        } else if (constructionType === type) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });
    
    // 헤더 제목 업데이트
    const headerTitle = document.getElementById('completed-orders-title');
    const totalCount = rows.length;
    
    if (type === 'all') {
        headerTitle.innerHTML = `<i class="fas fa-check-circle me-2"></i>완료된 주문 (${totalCount}건)`;
    } else {
        headerTitle.innerHTML = `<i class="fas fa-check-circle me-2"></i>완료된 주문 - ${type} (${visibleCount}/${totalCount}건)`;
    }
    
    // 빈 상태 메시지 표시/숨김
    const tableBody = completedSection.querySelector('.construction-row').closest('tbody');
    const emptyMessage = completedSection.querySelector('#empty-completed-construction-message');
    
    if (visibleCount === 0) {
        if (!emptyMessage) {
            const emptyRow = document.createElement('tr');
            emptyRow.id = 'empty-completed-construction-message';
            emptyRow.innerHTML = `
                <td colspan="12" class="text-center text-muted py-4">
                    <i class="fas fa-info-circle me-2"></i>
                    ${type === 'all' ? '완료된 주문이 없습니다.' : `완료된 ${type} 주문이 없습니다.`}
                </td>
            `;
            tableBody.appendChild(emptyRow);
        }
    } else {
        if (emptyMessage) {
            emptyMessage.remove();
        }
    }
}
