/** 메모 칸을 글에 맞춰 늘리고 저절로 저장한다. */

// 자동 크기 조정 텍스트 영역 설정
const autoResizeTextareas = document.querySelectorAll<HTMLTextAreaElement>('.auto-resize-textarea');

function adjustHeight(textarea: HTMLTextAreaElement): void {
    textarea.style.height = 'auto';
    textarea.style.height = Math.max(32, textarea.scrollHeight) + 'px';
}

export function bindAutoHeight(textarea: HTMLTextAreaElement): void {
    // 초기 높이 설정
    adjustHeight(textarea);
    
    // 입력 시 높이 조정
    textarea.addEventListener('input', function() {
        adjustHeight(this);
    });
    
    // 포커스 시 높이 조정
    textarea.addEventListener('focus', function() {
        adjustHeight(this);
    });
}

// 메모 자동 저장 기능
const memoTextareas = document.querySelectorAll<HTMLTextAreaElement>('.regional-memo');
const memoSaveTimeouts = new Map<string | undefined, number>();

function saveMemo(orderId: string | undefined, memo: string): void {
    fetch('/api/update_regional_memo', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            order_id: orderId,
            memo: memo
        }),
    })
    .then(response => response.json())
    .then((data: { success: boolean; message?: string }) => {
        if (!data.success) {
            console.error('메모 저장 실패:', data.message);
        }
    })
    .catch(error => {
        console.error('메모 저장 중 오류:', error);
    });
}

export function bindMemo(textarea: HTMLTextAreaElement): void {
    textarea.addEventListener('input', function() {
        const orderId = this.dataset.orderId;
        const memo = this.value;
        
        // 기존 타이머가 있으면 제거
        if (memoSaveTimeouts.has(orderId)) {
            clearTimeout(memoSaveTimeouts.get(orderId));
        }
        
        // 1초 후에 자동 저장
        const timeoutId = setTimeout(() => {
            saveMemo(orderId, memo);
            memoSaveTimeouts.delete(orderId);
        }, 1000);
        
        memoSaveTimeouts.set(orderId, timeoutId);
    });
    
    // 포커스를 잃을 때도 즉시 저장
    textarea.addEventListener('blur', function() {
        const orderId = this.dataset.orderId;
        const memo = this.value;
        
        // 기존 타이머가 있으면 제거하고 즉시 저장
        if (memoSaveTimeouts.has(orderId)) {
            clearTimeout(memoSaveTimeouts.get(orderId));
            memoSaveTimeouts.delete(orderId);
        }
        
        saveMemo(orderId, memo);
    });
}


/** 글 칸마다 높이 맞추기를 달고, 메모 칸마다 저장을 단다. */
export function startMemos(): void {
    autoResizeTextareas.forEach((textarea) => bindAutoHeight(textarea));
    memoTextareas.forEach((textarea) => bindMemo(textarea));
}
