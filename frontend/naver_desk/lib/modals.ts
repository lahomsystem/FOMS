/** 부트스트랩 창을 닫고 남은 흔적을 치운다. */
import { syncBulk } from '../list/picks';

export function onModalShow(event) {
    if (event.target && event.target.id === 'wb-modal-bulk') {
        syncBulk();
    }
}

/**
 * 교체돼 사라질 pane 안의 모달 인스턴스를 버린다.
 *
 * Bootstrap 은 인스턴스를 element 키 맵에 들고 있어서, 정리하지 않으면 행을 누를
 * 때마다 죽은 pane 이 쌓인다. 그보다 나쁜 건 **열린 채로 교체된 경우**다 —
 * 모달 요소만 사라지고 백드롭과 body.modal-open 이 남아 화면이 어둡게 잠긴다.
 */
export function teardownModals(root) {
    let wasOpen = false;
    root.querySelectorAll('.modal').forEach(function (el) {
        if (el.classList.contains('show')) {
            wasOpen = true;
        }
        const instance = modalInstance(el, false);
        if (instance) {
            try {
                instance.dispose();
            } catch (error) {
                /* 이미 정리된 인스턴스 — 무시해도 남는 게 없다. */
            }
        }
    });
    if (wasOpen) {
        clearModalArtifacts();
    }
}

function clearModalArtifacts() {
    document.querySelectorAll('.modal-backdrop').forEach(function (el) { el.remove(); });
    document.body.classList.remove('modal-open');
    document.body.style.removeProperty('overflow');
    document.body.style.removeProperty('padding-right');
}

export function modalInstance(el, create) {
    const Modal = window.bootstrap && window.bootstrap.Modal;
    if (!el || !Modal) {
        return null;
    }
    return create ? Modal.getOrCreateInstance(el) : Modal.getInstance(el);
}

/**
 * 모달을 닫고 실제로 닫힐 때까지 기다린다.
 *
 * pane 을 다시 받기 전에 반드시 거친다 — 열린 모달을 그대로 두고 pane 을 갈면
 * 백드롭만 남는다. 애니메이션 이벤트가 오지 않아도 진행은 막지 않는다.
 */
export function hideModal(el) {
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
