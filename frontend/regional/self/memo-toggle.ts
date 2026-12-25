/** 묶음마다 메모를 한 줄로 접거나 모두 펼치고, 그 상태를 기억한다. */

import { html, setHtml } from '../../shell/html';

type Textareas = HTMLTextAreaElement[] | NodeListOf<HTMLTextAreaElement>;

/** 묶음의 메모를 모두 펼치거나 한 줄로 접고, 단추의 그림을 맞춘다. */
function showMemos(section: string, expanded: boolean): void {
    getSectionTextareas(section).forEach((textarea) => {
        textarea.style.height = expanded ? 'auto' : '32px';
        textarea.style.overflow = 'hidden';
        textarea.style.resize = 'none';
        if (expanded) textarea.style.height = Math.max(32, textarea.scrollHeight) + 'px';
    });
    const button = document.querySelector(`.memo-toggle-btn[data-section="${section}"]`);
    if (button) setHtml(button, html`<i class="fas fa-${expanded ? 'minus' : 'plus'}"></i>`);
}

function toggleMemoVisibility(section: string): void {
    const opening = !isMemoExpanded(section);
    showMemos(section, opening);
    saveMemoState(section, opening ? 'expanded' : 'collapsed');
}

// 섹션별 메모 textarea 선택
function getSectionTextareas(section: string): Textareas {
    let textareas: Textareas = [];
    
    if (section === 'pending') {
        // 진행 중인 자가실측 섹션
        const pendingCard = (document.querySelector('.header-pending') as Element).closest('.card') as Element;
        textareas = pendingCard.querySelectorAll<HTMLTextAreaElement>('textarea.self-measurement-memo');
    } else if (section === 'scheduled') {
        // 설치예정인 자가실측 섹션
        const scheduledCard = (document.querySelector('.header-scheduled') as Element).closest('.card') as Element;
        textareas = scheduledCard.querySelectorAll<HTMLTextAreaElement>('textarea.self-measurement-memo');
    } else if (section === 'completed') {
        // 완료된 자가실측 섹션
        const completedCard = (document.querySelector('.header-completed') as Element).closest('.card') as Element;
        textareas = completedCard.querySelectorAll<HTMLTextAreaElement>('textarea.self-measurement-memo');
    }
    
    return textareas;
}

// 메모가 전체 모드인지 확인
function isMemoExpanded(section: string): boolean {
    const textareas = getSectionTextareas(section);
    if (textareas.length > 0) {
        const firstTextarea = textareas[0] as HTMLTextAreaElement;
        const height = parseInt(firstTextarea.style.height);
        return height > 32; // 32px보다 크면 전체 모드
    }
    return false; // 기본값은 1줄 모드
}

// 메모 클릭 시 자동 확장 기능
function addMemoClickHandlers(): void {
    document.querySelectorAll<HTMLTextAreaElement>('textarea.self-measurement-memo').forEach(function(textarea) {
        textarea.addEventListener('click', function() {
            const section = getSectionFromTextarea(this);
            if (section && !isMemoExpanded(section)) {
                // 1줄 모드일 때만 자동 확장
                toggleMemoVisibility(section);
            }
        });
    });
}

// textarea에서 섹션 정보 가져오기
function getSectionFromTextarea(textarea: HTMLTextAreaElement): string | null {
    const card = textarea.closest('.card');
    if (card) {
        const header = card.querySelector('.card-header');
        if (header) {
            if (header.classList.contains('header-pending')) return 'pending';
            if (header.classList.contains('header-scheduled')) return 'scheduled';
            if (header.classList.contains('header-completed')) return 'completed';
        }
    }
    return null;
}

// 메모 상태 저장
function saveMemoState(section: string, state: string): void {
    const key = `memo_state_${section}`;
    localStorage.setItem(key, state);
}

/** 지난번에 펼쳐 둔 묶음은 펼치고 나머지는 접는다. */
function restoreMemoStates(): void {
    ['pending', 'scheduled', 'completed'].forEach((section) => {
        showMemos(section, localStorage.getItem(`memo_state_${section}`) === 'expanded');
    });
}

/** 접는 단추와 메모 누르기를 달고, 지난번에 펼쳐 둔 묶음을 다시 펼친다. */
export function startMemoToggles(): void {
    document.querySelectorAll<HTMLElement>('.memo-toggle-btn').forEach((button) => {
        button.addEventListener('click', () => toggleMemoVisibility(button.dataset.section as string));
    });
    addMemoClickHandlers();
    restoreMemoStates();
}
