/** 진행 중 묶음을 실측 여부나 시공 구분으로 거른다. */

// 실측 상태 필터링 함수
function toggleMeasurementStatus(status) {
    const pendingSection = document.querySelector('.header-pending').closest('.card');
    const rows = pendingSection.querySelectorAll('.construction-row');
    const measurementButtons = pendingSection.querySelectorAll('button[onclick*="toggleMeasurementStatus"]');
    
    // 실측 필터 버튼들의 active 상태 제거
    measurementButtons.forEach(btn => {
        btn.classList.remove('active');
        btn.style.backgroundColor = '';
        btn.style.borderColor = '';
        btn.style.color = '';
    });
    
    // 클릭된 버튼 활성화
    event.target.classList.add('active');
    if (status === 'completed') {
        event.target.style.backgroundColor = '#198754';
        event.target.style.borderColor = '#198754';
    } else if (status === 'pending') {
        event.target.style.backgroundColor = '#dc3545';
        event.target.style.borderColor = '#dc3545';
    } else {
        event.target.style.backgroundColor = '#6c757d';
        event.target.style.borderColor = '#6c757d';
    }
    event.target.style.color = 'white';
    
    let visibleCount = 0;
    
    rows.forEach(row => {
        const measurementStatus = row.dataset.measurementStatus;
        
        if (status === 'all') {
            row.style.display = '';
            visibleCount++;
        } else if (measurementStatus === status) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });
    
    // 헤더 제목 업데이트
    const headerTitle = pendingSection.querySelector('.card-header h6');
    const totalCount = rows.length;
    const statusText = status === 'completed' ? '실측완료' : status === 'pending' ? '실측대기' : '전체';
    
    if (status === 'all') {
        headerTitle.innerHTML = `<i class="fas fa-clock me-2"></i>진행 중인 주문 (${totalCount}건)`;
    } else {
        headerTitle.innerHTML = `<i class="fas fa-clock me-2"></i>진행 중인 주문 - ${statusText} (${visibleCount}/${totalCount}건)`;
    }
    
    // 빈 상태 메시지 표시/숨김
    const tableBody = pendingSection.querySelector('.construction-row').closest('tbody');
    const emptyMessage = pendingSection.querySelector('#empty-measurement-message');
    
    if (visibleCount === 0) {
        if (!emptyMessage) {
            const emptyRow = document.createElement('tr');
            emptyRow.id = 'empty-measurement-message';
            emptyRow.innerHTML = `
                <td colspan="12" class="text-center text-muted py-4">
                    <i class="fas fa-info-circle me-2"></i>
                    ${status === 'all' ? '진행 중인 주문이 없습니다.' : `${statusText} 주문이 없습니다.`}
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

function toggleConstructionType(type) {
    const pendingSection = document.querySelector('.header-pending').closest('.card');
    const rows = pendingSection.querySelectorAll('.construction-row');
    const constructionButtons = pendingSection.querySelectorAll('button[onclick*="toggleConstructionType"]');
    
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
    const headerTitle = pendingSection.querySelector('.card-header h6');
    const totalCount = rows.length;
    
    if (type === 'all') {
        headerTitle.innerHTML = `<i class="fas fa-clock me-2"></i>진행 중인 주문 (${totalCount}건)`;
    } else {
        headerTitle.innerHTML = `<i class="fas fa-clock me-2"></i>진행 중인 주문 - ${type} (${visibleCount}/${totalCount}건)`;
    }
    
    // 빈 상태 메시지 표시/숨김
    const tableBody = pendingSection.querySelector('.construction-row').closest('tbody');
    const emptyMessage = pendingSection.querySelector('#empty-construction-message');
    
    if (visibleCount === 0) {
        if (!emptyMessage) {
            const emptyRow = document.createElement('tr');
            emptyRow.id = 'empty-construction-message';
            emptyRow.innerHTML = `
                <td colspan="12" class="text-center text-muted py-4">
                    <i class="fas fa-info-circle me-2"></i>
                    ${type === 'all' ? '진행 중인 주문이 없습니다.' : `${type} 주문이 없습니다.`}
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
