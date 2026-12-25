/** 부트스트랩 창을 닫고 남은 흔적을 치운다. */
import { syncBulk } from '../list/picks';

/** 부트스트랩 창 하나. 닫기에 더해 버리기까지 쓴다. */
interface OpenModal {
    show(): void;
    hide(): void;
    dispose(): void;
}

export function onModalShow(event: Event) {
    if (event.target && (event.target as HTMLElement).id === 'wb-modal-bulk') {
        syncBulk();
    }
}

/**
 * 곧 사라질 상세 칸의 창을 버린다.
 *
 * 부트스트랩이 창을 기억하고 있어서 버리지 않으면 줄을 누를 때마다 쌓인다. 창이 열린 채로 칸이 바뀌면
 * 어두운 막만 남아 화면이 잠기므로, 그때는 막도 치운다.
 */
export function teardownModals(root: HTMLElement) {
    let wasOpen = false;
    root.querySelectorAll<HTMLElement>('.modal').forEach(function (el: HTMLElement) {
        if (el.classList.contains('show')) {
            wasOpen = true;
        }
        const instance = modalInstance(el, false);
        if (instance) {
            try {
                instance.dispose();
            } catch (error) {
                /* 이미 버린 창이다. */
            }
        }
    });
    if (wasOpen) {
        clearModalArtifacts();
    }
}

function clearModalArtifacts() {
    document.querySelectorAll<HTMLElement>('.modal-backdrop').forEach(function (el) { el.remove(); });
    document.body.classList.remove('modal-open');
    document.body.style.removeProperty('overflow');
    document.body.style.removeProperty('padding-right');
}

export function modalInstance(el: HTMLElement | null, create: boolean): OpenModal | null {
    const Modal = window.bootstrap && window.bootstrap.Modal;
    if (!el || !Modal) {
        return null;
    }
    return (create ? Modal.getOrCreateInstance!(el) : Modal.getInstance(el)) as OpenModal | null;
}

/**
 * 창을 닫고 다 닫힐 때까지 기다린다. 상세 칸을 다시 받기 전에 거친다.
 * 닫혔다는 신호가 오지 않아도 0.6초 뒤에는 이어 간다.
 */
export function hideModal(el: HTMLElement | null): Promise<void> {
    return new Promise(function (resolve) {
        if (!el || !el.classList.contains('show')) {
            resolve();
            return;
        }
        const instance = modalInstance(el, true);
        if (!instance) {
            clearModalArtifacts();
            resolve();
            return;
        }
        let done = false;
        function finish() {
            if (!done) {
                done = true;
                resolve();
            }
        }
        el.addEventListener('hidden.bs.modal', finish, { once: true });
        window.setTimeout(finish, 600);
        try {
            instance.hide();
        } catch (error) {
            finish();
        }
    });
}
