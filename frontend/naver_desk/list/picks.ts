/** 여러 집을 고르고 한꺼번에 보낼 수를 센다. */
import { setText } from '../lib/dom';

/**
 * 벌크 대상 후보.
 *
 * 절대 규칙 5: **화면 목록 안**의 체크박스만 센다. 잠긴 행(취소·반품/취소 완료/이미
 * 발주확인)은 마크업이 `disabled` 로 낸다 — 여기서 다시 판정하지 않는다.
 */
function pickBoxes() {
    return Array.prototype.slice.call(
        document.querySelectorAll('#wb-queue input.wb-pick:not([disabled])'));
}

export function chosenBoxes() {
    return pickBoxes().filter(function (box) { return box.checked; });
}

export function syncBulk() {
    const bar = document.getElementById('wb-bulk');
    if (!bar) {
        return;
    }
    const boxes = pickBoxes();
    const chosen = boxes.filter(function (box) { return box.checked; });
    // 집 수만 읽히면 "2집" 이 실제로 상품주문 9건인 걸 모른다 — 둘을 함께 재진술한다.
    const items = chosen.reduce(function (sum, box) {
        return sum + (parseInt(box.dataset.count, 10) || 0);
    }, 0);

    // 진행 문구가 남아 있으면 선택이 0 이어도 바를 연다 — 화면을 다시 받으면 체크가
    // 풀리는데, 그때 바가 접히면 "다 됐는지" 를 말할 자리가 같이 사라진다.
    const note = document.getElementById('wb-bulk-note');
    const noteOn = !!(note && note.textContent.trim());
    bar.classList.toggle('on', chosen.length > 0 || noteOn);
    setText('wb-bulk-n', chosen.length);
    setText('wb-bulk-count', chosen.length);
    setText('wb-bulk-items', items);
    setText('wb-bulk-names', chosen.map(function (box) {
        return box.dataset.name || '';
    }).join(', '));

    const submit = document.getElementById('wb-bulk-submit');
    if (submit) {
        submit.disabled = chosen.length === 0;
    }
    const all = document.getElementById('wb-pick-all');
    // `모두 고르기` 는 찾기로 숨지 않은 줄만 고른다 — 켜짐 표시도 그 줄 기준이다(절대 규칙 5).
    const visible = visiblePickBoxes();
    if (all) {
        all.checked = visible.length > 0 && chosen.length === visible.length;
        all.indeterminate = chosen.length > 0 && chosen.length < visible.length;
    }
    // 목록 머리 `보이는 N줄`(P2 · N-12)과 `N주문 모두 고르기`(N-34)는 지금 보이는 줄로 센다 —
    // 찾기 칸 아래 수와 머리 수가 따로 놀지 않게. 찾기(applyFind)·교체 뒤 모두 이 자리를 지난다.
    const rows = document.getElementById('wb-visible')
        ? document.querySelectorAll('#wb-queue a.wb-row:not([hidden])') : null;
    if (rows) {
        setText('wb-visible', '보이는 ' + rows.length + '줄');
    }
    setText('wb-pick-all-n', visible.length);
}

/** 찾기로 숨지 않은 줄의 고를 수 있는 체크박스 — `모두 고르기` 가 고르는 대상(절대 규칙 5). */
function visiblePickBoxes() {
    return Array.prototype.slice.call(
        document.querySelectorAll('#wb-queue .wb-rowbox:not([hidden]) input.wb-pick:not([disabled])'));
}

export function togglePickAll(on) {
    (on ? visiblePickBoxes() : pickBoxes()).forEach(function (box) { box.checked = on; });
    syncBulk();
}

export function clearPicks() {
    togglePickAll(false);
    const all = document.getElementById('wb-pick-all');
    if (all) {
        all.checked = false;
        all.indeterminate = false;
    }
}
