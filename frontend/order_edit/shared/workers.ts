/** AS 접수와 품목별 시공자에 맞춰 시공자 칸을 채우거나 잠근다. */
import { erpFormatConstructionWorkers, erpNormalizeConstructionWorkers } from './names';
import { erpSetStatus } from './notice';

function erpConstructionWorkersEqual(left, right) {
    const a = erpNormalizeConstructionWorkers(left);
    const b = erpNormalizeConstructionWorkers(right);
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i += 1) {
        if (a[i] !== b[i]) return false;
    }
    return true;
}

// AS 접수 응답의 시공자 값(서버가 비웠으면 빈 배열)을 주문 화면의 시공자 칸과 직전 저장값 기억에 반영한다.
export function erpApplyAsRegisterWorkers(workers) {
    if (!Array.isArray(workers)) return;
    const names = erpNormalizeConstructionWorkers(workers);
    const inputEl = document.getElementById("erp-construction-workers");
    if (inputEl) inputEl.value = erpFormatConstructionWorkers(names);
    const sd = window.__erpLastStructuredData;
    if (sd && typeof sd === "object") {
        if (!sd.shipment || typeof sd.shipment !== "object" || Array.isArray(sd.shipment)) sd.shipment = {};
        sd.shipment.construction_workers = names;
        delete sd.shipment.item_workers; // AS 접수가 시공자 칸을 비우면 품목 칸도 같이 지운다(서버와 같게)
    }
    erpLockSplitWorkers(sd);
}

// 시공자 칸 옆 줄 하나(본 시공자 · 시공자 이력)를 찾고, 없으면 "이름표 + 빈칸" 모양으로 만들어 끼운다.
function erpAsOwnersPart(box, className, label, before) {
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

// AS 접수가 끝나면 본 시공자 · 칸 이름표('AS 기사') · 시공자 이력 한 줄을 서버가 돌려준 값으로 바로 바꾼다
// (새로 고침 없이 — 첫 AS 주문은 이 줄들이 아직 없으니 만든다). 글은 textContent 로만 넣는다.
export function erpApplyAsOwnersAfterRegister(data) {
    // 이름 칩(name-chips)이 이름표의 for 와 보이는 입력 칸을 '-entry' 로 바꿔 둔다 — 두 꼴을 다 찾는다.
    const label = document.querySelector('label[for="erp-construction-workers"], label[for="erp-construction-workers-entry"]');
    const box = label && label.parentNode;
    if (!box || !data) return;
    box.setAttribute('data-erp-as-owners', '');
    label.textContent = 'AS 기사';
    ['erp-construction-workers', 'erp-construction-workers-entry'].forEach(function (id) {
        const input = document.getElementById(id);
        if (input && input.placeholder && input.placeholder.indexOf('미정') !== 0) {
            input.placeholder = '미정 — ' + input.placeholder;
        }
    });
    const main = erpAsOwnersPart(box, 'erp-as-owners__main', '본 시공자', box.firstChild);
    let mainNames = main.querySelector('[data-erp-as-main-names]');
    if (!mainNames) {
        mainNames = document.createElement('span');
        mainNames.setAttribute('data-erp-as-main-names', '');
        main.appendChild(mainNames);
    }
    const names = Array.isArray(data.as_main_names) ? data.as_main_names : [];
    mainNames.textContent = names.join(', ') || '미정';
    const historyText = String(data.as_history_line || '');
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

// 품목마다 시공자를 다르게 정한 주문(shipment.item_workers)은 시공자 칸을 잠근다 — 고치는 곳은 출고표
// (설계서 2026-12-04-per-item-installer §2.3-10 · §8.6, 답 글 그대로). 서버도 그런 주문의 폼 시공자 칸은 버린다.
export function erpLockSplitWorkers(sd) {
    const el = document.getElementById("erp-construction-workers");
    if (!el || !el.parentNode) return;
    const map = sd && sd.shipment && sd.shipment.item_workers;
    const locked = !!(map && typeof map === "object" && !Array.isArray(map) && Object.keys(map).length);
    el.readOnly = locked;
    let note = el.parentNode.querySelector("[data-erp-workers-lock]");
    if (locked && !note) {
        note = document.createElement("div");
        note.className = "form-text";
        note.setAttribute("data-erp-workers-lock", "");
        note.textContent = "품목마다 다르게 정한 주문이에요. 출고표에서 고쳐 주세요";
        el.parentNode.appendChild(note);
    }
    if (note) note.hidden = !locked;
}

export function erpConfirmConstructionWorkerOverwrite() {
    const inputEl = document.getElementById("erp-construction-workers");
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
    if (typeof erpSetStatus === "function") {
        erpSetStatus("시공 담당자 변경이 취소되었습니다.", true);
    }
    return false;
}
