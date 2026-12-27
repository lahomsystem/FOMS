/** AS 접수와 품목별 시공자에 맞춰 시공자 칸을 채우거나 잠근다. */
import { erpFormatConstructionWorkers, erpNormalizeConstructionWorkers } from './names';
import { erpSetStatus } from './notice';
import type { OrderDocument, WorkerNames } from './types';

const workersField = (): HTMLInputElement | null => document.querySelector<HTMLInputElement>('#erp-construction-workers');

function erpConstructionWorkersEqual(left: WorkerNames, right: WorkerNames): boolean {
    const a = erpNormalizeConstructionWorkers(left);
    const b = erpNormalizeConstructionWorkers(right);
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i += 1) {
        if (a[i] !== b[i]) return false;
    }
    return true;
}

/** AS 접수의 서버 답에 든 시공자를 시공자 칸과 마지막으로 저장된 값에 넣는다. 서버가 비웠으면 빈 목록이 온다. */
export function erpApplyAsRegisterWorkers(workers?: WorkerNames): void {
    if (!Array.isArray(workers)) return;
    const names = erpNormalizeConstructionWorkers(workers);
    const inputEl = workersField();
    if (inputEl) inputEl.value = erpFormatConstructionWorkers(names);
    const sd = window.__erpLastStructuredData;
    if (sd && typeof sd === "object") {
        let shipment = sd.shipment;
        if (!shipment || typeof shipment !== "object" || Array.isArray(shipment)) {
            shipment = {};
            sd.shipment = shipment;
        }
        shipment.construction_workers = names;
        delete shipment.item_workers; // AS 접수가 시공자 칸을 비우면 품목마다 정한 시공자도 지운다. 서버도 그렇게 한다
    }
    erpLockSplitWorkers(sd);
}

/** 시공자 칸 옆의 줄 하나(본 시공자 · 시공자 이력)를 찾는다. 없으면 이름표를 단 빈 줄을 만들어 끼운다. */
function erpAsOwnersPart(box: HTMLElement, className: string, label: string, before: Node | null): Element {
    let part = box.querySelector('.' + className);
    if (part) return part;
    part = document.createElement('div');
    part.className = className;
    const tag = document.createElement('span');
    tag.className = 'erp-as-owners__label';
    tag.textContent = label;
    part.appendChild(tag);
    part.appendChild(document.createTextNode(' '));
    box.insertBefore(part, before);
    return part;
}

/** 본 시공자 이름을 적는다. 본 시공자 줄이 없으면 만든다. */
function showAsMainNames(box: HTMLElement, names: string[]): void {
    const main = erpAsOwnersPart(box, 'erp-as-owners__main', '본 시공자', box.firstChild);
    let mainNames = main.querySelector('[data-erp-as-main-names]');
    if (!mainNames) {
        mainNames = document.createElement('span');
        mainNames.setAttribute('data-erp-as-main-names', '');
        main.appendChild(mainNames);
    }
    mainNames.textContent = names.join(', ') || '미정';
}

/** 시공자 이력 줄을 바꾼다. 이력이 없으면 줄을 지운다. */
function showAsHistory(box: HTMLElement, historyText: string): void {
    let history = box.querySelector('[data-erp-as-history]');
    if (!historyText) {
        if (history) history.remove();
        return;
    }
    if (!history) {
        history = erpAsOwnersPart(box, 'erp-as-owners__history', '시공자 이력', null);
        history.setAttribute('data-erp-as-history', '');
    }
    const tag = history.querySelector('.erp-as-owners__label');
    while (history.lastChild && history.lastChild !== tag) history.removeChild(history.lastChild);
    history.appendChild(document.createTextNode(' ' + historyText));
}

/** AS 접수의 서버 답에서 시공자 칸이 읽는 값. */
interface AsOwners {
    as_main_names?: string[] | null;
    as_history_line?: string | null;
}

/**
 * AS 접수가 끝나면 본 시공자 · 칸 이름표('AS 기사') · 시공자 이력을 서버가 준 값으로 바로 바꾼다.
 * 처음 AS 를 받은 주문에는 이 줄들이 없으니 만든다. 이름은 꼭 글로만 넣는다.
 */
export function erpApplyAsOwnersAfterRegister(data?: AsOwners | null): void {
    // 이름을 하나씩 넣는 칸으로 바뀐 화면은 이름표와 입력 칸의 이름 뒤에 '-entry' 가 붙는다. 두 가지를 다 찾는다.
    const label = document.querySelector('label[for="erp-construction-workers"], label[for="erp-construction-workers-entry"]');
    const box = label && label.parentElement;
    if (!box || !data) return;
    box.setAttribute('data-erp-as-owners', '');
    label.textContent = 'AS 기사';
    ['erp-construction-workers', 'erp-construction-workers-entry'].forEach(function (id) {
        const input = document.querySelector<HTMLInputElement>('#' + id);
        if (input && input.placeholder && input.placeholder.indexOf('미정') !== 0) {
            input.placeholder = '미정 — ' + input.placeholder;
        }
    });
    showAsMainNames(box, Array.isArray(data.as_main_names) ? data.as_main_names : []);
    showAsHistory(box, String(data.as_history_line || ''));
}

/** 품목마다 시공자를 다르게 정한 주문은 시공자 칸을 잠근다. 고치는 곳은 출고표이고, 서버도 그런 주문의 시공자 칸은 받지 않는다. */
export function erpLockSplitWorkers(sd?: OrderDocument | null): void {
    const el = workersField();
    if (!el || !el.parentNode) return;
    const map = sd && sd.shipment && sd.shipment.item_workers;
    const locked = !!(map && typeof map === "object" && !Array.isArray(map) && Object.keys(map).length);
    el.readOnly = locked;
    let note = el.parentNode.querySelector<HTMLElement>("[data-erp-workers-lock]");
    if (locked && !note) {
        note = document.createElement("div");
        note.className = "form-text";
        note.setAttribute("data-erp-workers-lock", "");
        note.textContent = "품목마다 다르게 정한 주문이에요. 출고표에서 고쳐 주세요";
        el.parentNode.appendChild(note);
    }
    if (note) note.hidden = !locked;
}

export function erpConfirmConstructionWorkerOverwrite(): boolean {
    const inputEl = workersField();
    if (!inputEl) return true;

    const previousWorkers = erpNormalizeConstructionWorkers(
        window.__erpLastStructuredData?.shipment?.construction_workers
    );
    const nextWorkers = erpNormalizeConstructionWorkers(inputEl.value);
    if (!previousWorkers.length || erpConstructionWorkersEqual(previousWorkers, nextWorkers)) {
        inputEl.value = erpFormatConstructionWorkers(nextWorkers);
        return true;
    }

    const nextLabel = nextWorkers.length ? nextWorkers.join("\n") : "공란";
    const confirmed = window.confirm(
        "현재 출고 대시보드 시공자: " +
        previousWorkers.join(", ") +
        ". " +
        nextLabel +
        "(으)로 변경하시겠습니까?"
    );
    if (confirmed) {
        inputEl.value = erpFormatConstructionWorkers(nextWorkers);
        return true;
    }

    inputEl.value = erpFormatConstructionWorkers(previousWorkers);
    erpSetStatus("시공 담당자 변경이 취소되었습니다.", true);
    return false;
}
